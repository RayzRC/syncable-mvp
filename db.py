"""Database schema, seeding, and booking validation for SyncAble MVP."""

from __future__ import annotations

import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Any

from werkzeug.security import generate_password_hash

BOOKING_SOURCES = ("Agoda", "Airbnb", "WhatsApp", "Walk-in", "Direct")
BOOKING_STATUSES = ("pending", "confirmed", "declined")
DEPOSIT_STATUSES = ("paid", "unpaid")
UNIT_TYPES = ("Whole house", "Room", "Chalet")
SABAH_TZ = timezone(timedelta(hours=8))

DEFAULT_DEMO_SETTINGS = {
    "whatsapp_number": "+60198881234",
    "deposit_amount": "50% of total stay (min. RM 100)",
    "deposit_bank": "Maybank / DuitNow",
    "deposit_account": "5101-2345-6789 (Demo Homestay Sabah)",
    "deposit_instructions": "Transfer the deposit within 24 hours and send your payment receipt via WhatsApp.",
    "deposit_details": "50% deposit via Maybank / DuitNow 5101-2345-6789 (Demo Homestay Sabah)",
    "house_rules": "Check-in 2:00 PM, Check-out 12:00 PM. No smoking indoors. Quiet hours after 10:00 PM.",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS homestays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    location TEXT NOT NULL DEFAULT '',
    host_email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    whatsapp_number TEXT NOT NULL DEFAULT '',
    deposit_details TEXT NOT NULL DEFAULT '',
    deposit_amount TEXT NOT NULL DEFAULT '',
    deposit_bank TEXT NOT NULL DEFAULT '',
    deposit_account TEXT NOT NULL DEFAULT '',
    deposit_instructions TEXT NOT NULL DEFAULT '',
    house_rules TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homestay_id INTEGER NOT NULL REFERENCES homestays(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    unit_type TEXT NOT NULL DEFAULT 'Room',
    description TEXT NOT NULL DEFAULT '',
    capacity INTEGER NOT NULL DEFAULT 2,
    nightly_rate INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homestay_id INTEGER NOT NULL REFERENCES homestays(id) ON DELETE CASCADE,
    room_id INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    guest_name TEXT NOT NULL,
    guest_phone TEXT NOT NULL,
    check_in TEXT NOT NULL,
    check_out TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed',
    deposit_status TEXT NOT NULL DEFAULT 'unpaid',
    private_token TEXT NOT NULL UNIQUE,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_bookings_homestay_dates
    ON bookings (homestay_id, check_in, check_out);

CREATE INDEX IF NOT EXISTS idx_bookings_room_status_dates
    ON bookings (room_id, status, check_in, check_out);
"""


def now_sabah_iso() -> str:
    """Return current Sabah time (UTC+8) formatted as YYYY-MM-DD HH:MM:SS."""
    return datetime.now(SABAH_TZ).strftime("%Y-%m-%d %H:%M:%S")


def format_created_at(raw: str | None) -> str:
    """Format stored timestamp into a readable '06 Dec 2026, 2:53 PM' string."""
    if not raw:
        return ""
    text = raw.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(text[:19], fmt)
            hour_12 = dt.hour % 12 or 12
            ampm = "AM" if dt.hour < 12 else "PM"
            return f"{dt.strftime('%d %b %Y')}, {hour_12}:{dt.minute:02d} {ampm}"
        except ValueError:
            continue
    return text


def validate_malaysian_phone(raw: str) -> tuple[str | None, str | None]:
    """Validate and normalize a Malaysian phone number.

    Removes spaces and dashes, allows optional leading '+', requires 9 to 12 digits
    with a valid Malaysian prefix (0..., 60..., or +60...).
    """
    cleaned = re.sub(r"[\s-]+", "", (raw or "").strip())
    if not cleaned:
        return None, "Phone number is required."
    if not re.fullmatch(r"\+?\d+", cleaned):
        return (
            None,
            "Phone number must contain digits only (optional + at the start, e.g. 0123456789 or +60123456789).",
        )
    digits = cleaned.lstrip("+")
    if not (9 <= len(digits) <= 12):
        return (
            None,
            "Please enter a valid Malaysian phone number (9 to 12 digits, e.g. 0123456789 or +60123456789).",
        )
    if cleaned.startswith("+"):
        if not cleaned.startswith("+60"):
            return (
                None,
                "International format must start with +60 (e.g. +60123456789).",
            )
    elif not (cleaned.startswith("0") or cleaned.startswith("60")):
        return (
            None,
            "Malaysian phone numbers must start with 0, 60, or +60 (e.g. 0123456789).",
        )
    return cleaned, None


def canonical_malaysian_phone(phone: str) -> str:
    """Convert normalized Malaysian phone to 60... digits for WhatsApp and matching."""
    cleaned = re.sub(r"[\s-]+", "", (phone or "").strip())
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if cleaned.startswith("0"):
        return "60" + cleaned[1:]
    return cleaned


def get_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and Row factory enabled."""
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _ensure_schema_migrations(conn: sqlite3.Connection) -> None:
    """Safely add new columns to existing databases."""
    cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(homestays)").fetchall()
    }
    new_cols = {
        "deposit_amount": "TEXT NOT NULL DEFAULT ''",
        "deposit_bank": "TEXT NOT NULL DEFAULT ''",
        "deposit_account": "TEXT NOT NULL DEFAULT ''",
        "deposit_instructions": "TEXT NOT NULL DEFAULT ''",
    }
    for col_name, col_def in new_cols.items():
        if col_name not in cols:
            conn.execute(f"ALTER TABLE homestays ADD COLUMN {col_name} {col_def};")

    room_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(rooms)").fetchall()
    }
    if "unit_type" not in room_cols:
        conn.execute("ALTER TABLE rooms ADD COLUMN unit_type TEXT NOT NULL DEFAULT 'Room';")
        conn.execute("UPDATE rooms SET unit_type = 'Chalet' WHERE name LIKE '%Chalet%';")

    # Backfill demo homestay structured deposit fields if blank
    conn.execute(
        """
        UPDATE homestays
        SET deposit_amount = CASE WHEN deposit_amount = '' THEN ? ELSE deposit_amount END,
            deposit_bank = CASE WHEN deposit_bank = '' THEN ? ELSE deposit_bank END,
            deposit_account = CASE WHEN deposit_account = '' THEN ? ELSE deposit_account END,
            deposit_instructions = CASE WHEN deposit_instructions = '' THEN ? ELSE deposit_instructions END
        WHERE slug = 'demo-homestay'
        """,
        (
            DEFAULT_DEMO_SETTINGS["deposit_amount"],
            DEFAULT_DEMO_SETTINGS["deposit_bank"],
            DEFAULT_DEMO_SETTINGS["deposit_account"],
            DEFAULT_DEMO_SETTINGS["deposit_instructions"],
        ),
    )
    conn.commit()


def init_db(db_path: str, seed: bool = True) -> None:
    """Create tables, run lightweight migrations, and optionally seed demo homestays."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        _ensure_schema_migrations(conn)
        conn.commit()
        if seed:
            seed_demo_data(conn)
    finally:
        conn.close()


def _seed_rumah_tamu_kampung(conn: sqlite3.Connection, today: date) -> None:
    """Insert second demo homestay 'Rumah Tamu Kampung' with 1 whole-house unit if missing."""
    exists = conn.execute(
        "SELECT id FROM homestays WHERE slug = 'rumah-tamu-kampung'"
    ).fetchone()
    if exists is not None:
        return

    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO homestays (
            name, slug, location, host_email, password_hash,
            whatsapp_number, deposit_details,
            deposit_amount, deposit_bank, deposit_account, deposit_instructions,
            house_rules
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Rumah Tamu Kampung",
            "rumah-tamu-kampung",
            "Kota Belud, Sabah",
            "kampung@rumahtamu.my",
            generate_password_hash("kampung123"),
            "+60138885678",
            "RM 150 booking deposit via Bank Islam 1001-2233-4455 (Rumah Tamu Kampung)",
            "RM 150 flat booking deposit",
            "Bank Islam / DuitNow",
            "1001-2233-4455 (Rumah Tamu Kampung)",
            "Send your transfer receipt on WhatsApp within 24 hours after confirmation.",
            "Check-in 2:00 PM, Check-out 12:00 PM. Whole house for family stays. Please keep the compound clean and avoid loud noise after 10:30 PM.",
        ),
    )
    kampung_id = cur.lastrowid

    cur.execute(
        """
        INSERT INTO rooms (homestay_id, name, unit_type, description, capacity, nightly_rate, sort_order)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            kampung_id,
            "Rumah Kampung (3 Bedrooms)",
            "Whole house",
            "Entire wooden kampung house with 3 bedrooms, kitchen & paddy-field verandah",
            6,
            350,
            1,
        ),
    )
    unit_id = int(cur.lastrowid)

    def d(offset_days: int) -> str:
        return (today + timedelta(days=offset_days)).isoformat()

    now_dt = datetime.now(SABAH_TZ)
    sample_bookings = [
        ("Noraini Salleh", "+60198884411", d(2), d(5), "WhatsApp", "confirmed", "paid", "Family gathering"),
        ("Kelvin Chong", "+60168887722", d(10), d(13), "Direct", "confirmed", "unpaid", "Weekend trip"),
    ]
    for idx, (g_name, g_phone, ci, co, src, st, dep, notes) in enumerate(sample_bookings):
        created_ts = (now_dt - timedelta(hours=4 - idx)).strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            """
            INSERT INTO bookings (
                homestay_id, room_id, guest_name, guest_phone,
                check_in, check_out, source, status, deposit_status,
                private_token, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kampung_id,
                unit_id,
                g_name,
                g_phone,
                ci,
                co,
                src,
                st,
                dep,
                secrets.token_urlsafe(16),
                notes,
                created_ts,
            ),
        )
    conn.commit()


def seed_demo_data(conn: sqlite3.Connection, anchor_date: date | None = None) -> None:
    """Insert Demo Homestay (3 units) and Rumah Tamu Kampung (1 whole-house unit) idempotently."""
    today = anchor_date or date.today()
    demo_exists = conn.execute(
        "SELECT id FROM homestays WHERE slug = 'demo-homestay'"
    ).fetchone()

    if demo_exists is None:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO homestays (
                name, slug, location, host_email, password_hash,
                whatsapp_number, deposit_details,
                deposit_amount, deposit_bank, deposit_account, deposit_instructions,
                house_rules
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Demo Homestay",
                "demo-homestay",
                "Kundasang, Sabah",
                "host@demohomestay.my",
                generate_password_hash("sabah123"),
                DEFAULT_DEMO_SETTINGS["whatsapp_number"],
                DEFAULT_DEMO_SETTINGS["deposit_details"],
                DEFAULT_DEMO_SETTINGS["deposit_amount"],
                DEFAULT_DEMO_SETTINGS["deposit_bank"],
                DEFAULT_DEMO_SETTINGS["deposit_account"],
                DEFAULT_DEMO_SETTINGS["deposit_instructions"],
                DEFAULT_DEMO_SETTINGS["house_rules"],
            ),
        )
        homestay_id = cur.lastrowid

        rooms_seed = [
            ("Kinabalu View Room", "Room", "Queen bed, mountain view balcony", 2, 180, 1),
            ("Tanjung Garden Chalet", "Chalet", "2 Queen beds, private garden patio", 4, 240, 2),
            ("Semporna Loft", "Room", "King + 1 single bed, breezy attic", 3, 210, 3),
        ]
        room_ids: list[int] = []
        for name, u_type, desc, cap, rate, order in rooms_seed:
            cur.execute(
                """
                INSERT INTO rooms (homestay_id, name, unit_type, description, capacity, nightly_rate, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (homestay_id, name, u_type, desc, cap, rate, order),
            )
            room_ids.append(int(cur.lastrowid))

        def d(offset_days: int) -> str:
            return (today + timedelta(days=offset_days)).isoformat()

        # 6 confirmed bookings + 1 pending request across the 3 units
        bookings_seed = [
            (room_ids[0], "Aiman Hakim", "+60123456701", d(-3), d(1), "Agoda", "confirmed", "paid", "Early check-in requested"),
            (room_ids[0], "Sarah Lim", "+60168882211", d(4), d(7), "Airbnb", "confirmed", "paid", "Anniversary trip"),
            (room_ids[0], "Dayang Nurul", "+60138765432", d(10), d(13), "Direct", "pending", "unpaid", "Waiting for host confirmation"),
            (room_ids[1], "Jason Wong", "+60198112233", d(-1), d(2), "WhatsApp", "confirmed", "paid", "Family of 4"),
            (room_ids[1], "Farah Aziz", "+60175554433", d(5), d(8), "Walk-in", "confirmed", "unpaid", "Pay balance on arrival"),
            (room_ids[2], "Elena Tan", "+601122334455", d(1), d(4), "Direct", "confirmed", "paid", ""),
            (room_ids[2], "Razif Omar", "+60149998877", d(9), d(12), "Agoda", "confirmed", "unpaid", "Late check-in ~8pm"),
        ]

        now_dt = datetime.now(SABAH_TZ)
        for idx, (room_id, guest_name, guest_phone, check_in, check_out, source, status, deposit_status, notes) in enumerate(bookings_seed):
            created_ts = (now_dt - timedelta(hours=len(bookings_seed) - idx)).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """
                INSERT INTO bookings (
                    homestay_id, room_id, guest_name, guest_phone,
                    check_in, check_out, source, status, deposit_status,
                    private_token, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    homestay_id,
                    room_id,
                    guest_name,
                    guest_phone,
                    check_in,
                    check_out,
                    source,
                    status,
                    deposit_status,
                    secrets.token_urlsafe(16),
                    notes,
                    created_ts,
                ),
            )
        conn.commit()

    _seed_rumah_tamu_kampung(conn, today)


def parse_iso_date(value: str) -> date | None:
    """Parse YYYY-MM-DD string into a date object, returning None if invalid."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def find_overlapping_confirmed_booking(
    conn: sqlite3.Connection,
    room_id: int,
    check_in: str,
    check_out: str,
    exclude_booking_id: int | None = None,
) -> sqlite3.Row | None:
    """Return an existing confirmed booking on room_id overlapping [check_in, check_out), if any.

    Same-day turnover (existing check_out == new check_in, or vice versa) is allowed.
    """
    query = """
        SELECT id, guest_name, check_in, check_out, source
        FROM bookings
        WHERE room_id = ?
          AND status = 'confirmed'
          AND check_in < ?
          AND check_out > ?
    """
    params: list[Any] = [room_id, check_out, check_in]
    if exclude_booking_id is not None:
        query += " AND id != ?"
        params.append(exclude_booking_id)
    query += " ORDER BY check_in LIMIT 1"
    return conn.execute(query, params).fetchone()


def find_duplicate_pending_request(
    conn: sqlite3.Connection,
    *,
    room_id: int,
    check_in: str,
    check_out: str,
    guest_phone: str,
) -> sqlite3.Row | None:
    """Return an existing pending request for the same room, dates, and guest phone."""
    target_canon = canonical_malaysian_phone(guest_phone)
    rows = conn.execute(
        """
        SELECT id, guest_phone, private_token
        FROM bookings
        WHERE room_id = ?
          AND status = 'pending'
          AND check_in = ?
          AND check_out = ?
        """,
        (room_id, check_in, check_out),
    ).fetchall()
    for row in rows:
        if canonical_malaysian_phone(row["guest_phone"]) == target_canon:
            return row
    return None


def find_overlapping_pending_ids(
    conn: sqlite3.Connection,
    homestay_id: int,
) -> set[int]:
    """Return IDs of pending bookings that overlap another pending booking in the same room."""
    rows = conn.execute(
        """
        SELECT id, room_id, check_in, check_out
        FROM bookings
        WHERE homestay_id = ?
          AND status = 'pending'
        """,
        (homestay_id,),
    ).fetchall()
    overlapping: set[int] = set()
    for i, a in enumerate(rows):
        for b in rows[i + 1 :]:
            if (
                a["room_id"] == b["room_id"]
                and a["check_in"] < b["check_out"]
                and a["check_out"] > b["check_in"]
            ):
                overlapping.add(int(a["id"]))
                overlapping.add(int(b["id"]))
    return overlapping


def validate_and_create_booking(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    room_id: int,
    guest_name: str,
    guest_phone: str,
    check_in_str: str,
    check_out_str: str,
    source: str,
    status: str = "confirmed",
    deposit_status: str = "unpaid",
    notes: str = "",
    public_mode: bool = False,
) -> tuple[int | None, str | None]:
    """Validate booking fields, Malaysian phone, date order, duplicates, and overlaps.

    Returns (booking_id, None) on success or (None, error_message) on validation error.
    """
    guest_name = (guest_name or "").strip()
    notes = (notes or "").strip()

    if not guest_name:
        return None, "Guest name is required."

    normalized_phone, phone_err = validate_malaysian_phone(guest_phone)
    if phone_err is not None or normalized_phone is None:
        return None, phone_err or "Invalid Malaysian phone number."

    room = conn.execute(
        "SELECT id, name FROM rooms WHERE id = ? AND homestay_id = ?",
        (room_id, homestay_id),
    ).fetchone()
    if room is None:
        return None, "Selected unit was not found for this homestay."

    check_in = parse_iso_date(check_in_str)
    check_out = parse_iso_date(check_out_str)
    if check_in is None or check_out is None:
        return None, "Please enter valid check-in and check-out dates (YYYY-MM-DD)."
    if public_mode and check_in < date.today():
        return None, "Check-in date cannot be in the past."
    if check_out <= check_in:
        return None, "Check-out date must be after check-in date."

    if public_mode:
        source = "Direct"
        status = "pending"
        deposit_status = "unpaid"
    else:
        if source not in BOOKING_SOURCES:
            return None, f"Invalid booking source. Choose one of: {', '.join(BOOKING_SOURCES)}."
        if status not in ("confirmed", "pending"):
            return None, "Manual booking status must be confirmed or pending."
        if deposit_status not in DEPOSIT_STATUSES:
            return None, "Deposit status must be paid or unpaid."

    # Confirmed bookings block the room; any overlapping request or booking is refused.
    conflict = find_overlapping_confirmed_booking(
        conn,
        room_id=room_id,
        check_in=check_in.isoformat(),
        check_out=check_out.isoformat(),
    )
    if conflict is not None:
        if public_mode:
            return (
                None,
                f"Sorry, {room['name']} is already booked for part of those dates. Please pick free dates.",
            )
        return (
            None,
            f"Dates overlap with confirmed booking for {conflict['guest_name']} "
            f"({conflict['check_in']} to {conflict['check_out']}) in {room['name']}.",
        )

    if status == "pending":
        duplicate = find_duplicate_pending_request(
            conn,
            room_id=room_id,
            check_in=check_in.isoformat(),
            check_out=check_out.isoformat(),
            guest_phone=normalized_phone,
        )
        if duplicate is not None:
            return (
                None,
                "A pending request for this unit and dates with the same phone number already exists.",
            )

    cur = conn.execute(
        """
        INSERT INTO bookings (
            homestay_id, room_id, guest_name, guest_phone,
            check_in, check_out, source, status, deposit_status,
            private_token, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            homestay_id,
            room_id,
            guest_name,
            normalized_phone,
            check_in.isoformat(),
            check_out.isoformat(),
            source,
            status,
            deposit_status,
            secrets.token_urlsafe(16),
            notes,
            now_sabah_iso(),
        ),
    )
    conn.commit()
    return int(cur.lastrowid), None


def confirm_booking(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    booking_id: int,
) -> tuple[sqlite3.Row | None, str | None]:
    """Confirm a pending booking if it does not overlap any confirmed booking on that room."""
    booking = conn.execute(
        """
        SELECT b.*, r.name AS room_name
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.id = ? AND b.homestay_id = ?
        """,
        (booking_id, homestay_id),
    ).fetchone()
    if booking is None:
        return None, "Booking not found."
    if booking["status"] == "confirmed":
        return booking, None
    if booking["status"] == "declined":
        return None, "Declined bookings cannot be confirmed."

    conflict = find_overlapping_confirmed_booking(
        conn,
        room_id=booking["room_id"],
        check_in=booking["check_in"],
        check_out=booking["check_out"],
        exclude_booking_id=booking_id,
    )
    if conflict is not None:
        return (
            None,
            f"Cannot confirm {booking['guest_name']}: dates overlap with confirmed booking "
            f"for {conflict['guest_name']} ({conflict['check_in']} to {conflict['check_out']}) "
            f"in {booking['room_name']}.",
        )

    conn.execute(
        "UPDATE bookings SET status = 'confirmed' WHERE id = ? AND homestay_id = ?",
        (booking_id, homestay_id),
    )
    conn.commit()
    updated = conn.execute(
        """
        SELECT b.*, r.name AS room_name
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.id = ? AND b.homestay_id = ?
        """,
        (booking_id, homestay_id),
    ).fetchone()
    return updated, None


def decline_booking(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    booking_id: int,
) -> tuple[sqlite3.Row | None, str | None]:
    """Decline a booking request so its dates remain open."""
    booking = conn.execute(
        """
        SELECT b.*, r.name AS room_name
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.id = ? AND b.homestay_id = ?
        """,
        (booking_id, homestay_id),
    ).fetchone()
    if booking is None:
        return None, "Booking not found."

    conn.execute(
        "UPDATE bookings SET status = 'declined' WHERE id = ? AND homestay_id = ?",
        (booking_id, homestay_id),
    )
    conn.commit()
    updated = conn.execute(
        """
        SELECT b.*, r.name AS room_name
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.id = ? AND b.homestay_id = ?
        """,
        (booking_id, homestay_id),
    ).fetchone()
    return updated, None


def update_deposit_status(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    booking_id: int,
    deposit_status: str,
) -> tuple[sqlite3.Row | None, str | None]:
    """Update deposit status ('paid' or 'unpaid') for a homestay's booking."""
    if deposit_status not in DEPOSIT_STATUSES:
        return None, "Invalid deposit status."
    booking = conn.execute(
        """
        SELECT b.*, r.name AS room_name
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.id = ? AND b.homestay_id = ?
        """,
        (booking_id, homestay_id),
    ).fetchone()
    if booking is None:
        return None, "Booking not found."

    conn.execute(
        "UPDATE bookings SET deposit_status = ? WHERE id = ? AND homestay_id = ?",
        (deposit_status, booking_id, homestay_id),
    )
    conn.commit()
    updated = conn.execute(
        """
        SELECT b.*, r.name AS room_name
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        WHERE b.id = ? AND b.homestay_id = ?
        """,
        (booking_id, homestay_id),
    ).fetchone()
    return updated, None


def update_homestay_settings(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    whatsapp_number: str,
    deposit_amount: str,
    deposit_bank: str,
    deposit_account: str,
    deposit_instructions: str,
    house_rules: str,
) -> str | None:
    """Validate and save homestay WhatsApp, deposit details, and house rules."""
    normalized_wa, wa_err = validate_malaysian_phone(whatsapp_number)
    if wa_err is not None or normalized_wa is None:
        return wa_err or "Invalid WhatsApp number."

    deposit_amount = (deposit_amount or "").strip()
    deposit_bank = (deposit_bank or "").strip()
    deposit_account = (deposit_account or "").strip()
    deposit_instructions = (deposit_instructions or "").strip()
    house_rules = (house_rules or "").strip()

    if not deposit_amount or not deposit_bank or not deposit_account:
        return "Deposit amount, bank/e-wallet name, and account number are required."
    if not house_rules:
        return "House rules cannot be empty."

    summary_details = f"{deposit_amount} via {deposit_bank} {deposit_account}"
    conn.execute(
        """
        UPDATE homestays
        SET whatsapp_number = ?,
            deposit_amount = ?,
            deposit_bank = ?,
            deposit_account = ?,
            deposit_instructions = ?,
            deposit_details = ?,
            house_rules = ?
        WHERE id = ?
        """,
        (
            normalized_wa,
            deposit_amount,
            deposit_bank,
            deposit_account,
            deposit_instructions,
            summary_details,
            house_rules,
            homestay_id,
        ),
    )
    conn.commit()
    return None


def get_booking_by_token(conn: sqlite3.Connection, token: str) -> sqlite3.Row | None:
    """Fetch a booking by its private token along with unit and homestay details."""
    if not token:
        return None
    return conn.execute(
        """
        SELECT b.*,
               r.name AS room_name,
               r.unit_type AS unit_type,
               r.nightly_rate AS room_rate,
               h.name AS homestay_name,
               h.slug AS homestay_slug,
               h.location AS homestay_location,
               h.whatsapp_number AS host_whatsapp,
               h.deposit_amount,
               h.deposit_bank,
               h.deposit_account,
               h.deposit_instructions,
               h.house_rules
        FROM bookings b
        JOIN rooms r ON r.id = b.room_id
        JOIN homestays h ON h.id = b.homestay_id
        WHERE b.private_token = ?
        """,
        (token,),
    ).fetchone()


def _validate_unit_fields(
    name: str,
    unit_type: str,
    nightly_rate_raw: str | int,
    capacity_raw: str | int,
    description: str,
) -> tuple[dict[str, Any] | None, str | None]:
    name = (name or "").strip()
    unit_type = (unit_type or "").strip()
    description = (description or "").strip()

    if not name:
        return None, "Unit name is required."
    if unit_type not in UNIT_TYPES:
        return None, f"Unit type must be one of: {', '.join(UNIT_TYPES)}."

    try:
        nightly_rate = int(nightly_rate_raw)
    except (TypeError, ValueError):
        return None, "Price per night must be a whole number (RM)."
    if nightly_rate < 0:
        return None, "Price per night cannot be negative."

    try:
        capacity = int(capacity_raw)
    except (TypeError, ValueError):
        return None, "Max guests must be a whole number."
    if capacity < 1:
        return None, "Max guests must be at least 1."

    return {
        "name": name,
        "unit_type": unit_type,
        "nightly_rate": nightly_rate,
        "capacity": capacity,
        "description": description,
    }, None


def create_unit(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    name: str,
    unit_type: str,
    nightly_rate: str | int,
    capacity: str | int,
    description: str = "",
) -> tuple[int | None, str | None]:
    """Create a new unit for a homestay."""
    cleaned, err = _validate_unit_fields(name, unit_type, nightly_rate, capacity, description)
    if err is not None or cleaned is None:
        return None, err

    max_order = conn.execute(
        "SELECT COALESCE(MAX(sort_order), 0) AS m FROM rooms WHERE homestay_id = ?",
        (homestay_id,),
    ).fetchone()["m"]

    cur = conn.execute(
        """
        INSERT INTO rooms (homestay_id, name, unit_type, description, capacity, nightly_rate, sort_order)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            homestay_id,
            cleaned["name"],
            cleaned["unit_type"],
            cleaned["description"],
            cleaned["capacity"],
            cleaned["nightly_rate"],
            int(max_order) + 1,
        ),
    )
    conn.commit()
    return int(cur.lastrowid), None


def update_unit(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    unit_id: int,
    name: str,
    unit_type: str,
    nightly_rate: str | int,
    capacity: str | int,
    description: str = "",
) -> str | None:
    """Update an existing unit owned by homestay_id."""
    existing = conn.execute(
        "SELECT id FROM rooms WHERE id = ? AND homestay_id = ?",
        (unit_id, homestay_id),
    ).fetchone()
    if existing is None:
        return "Unit not found."

    cleaned, err = _validate_unit_fields(name, unit_type, nightly_rate, capacity, description)
    if err is not None or cleaned is None:
        return err

    conn.execute(
        """
        UPDATE rooms
        SET name = ?, unit_type = ?, description = ?, capacity = ?, nightly_rate = ?
        WHERE id = ? AND homestay_id = ?
        """,
        (
            cleaned["name"],
            cleaned["unit_type"],
            cleaned["description"],
            cleaned["capacity"],
            cleaned["nightly_rate"],
            unit_id,
            homestay_id,
        ),
    )
    conn.commit()
    return None


def delete_unit(
    conn: sqlite3.Connection,
    *,
    homestay_id: int,
    unit_id: int,
) -> str | None:
    """Delete a unit if it is not the last unit and has no confirmed or pending bookings."""
    existing = conn.execute(
        "SELECT id, name FROM rooms WHERE id = ? AND homestay_id = ?",
        (unit_id, homestay_id),
    ).fetchone()
    if existing is None:
        return "Unit not found."

    total_units = conn.execute(
        "SELECT COUNT(*) AS cnt FROM rooms WHERE homestay_id = ?",
        (homestay_id,),
    ).fetchone()["cnt"]
    if total_units <= 1:
        return "You must keep at least 1 unit in your homestay."

    active_bookings = conn.execute(
        """
        SELECT COUNT(*) AS cnt FROM bookings
        WHERE room_id = ? AND homestay_id = ? AND status IN ('confirmed', 'pending')
        """,
        (unit_id, homestay_id),
    ).fetchone()["cnt"]
    if active_bookings > 0:
        return f"Cannot delete '{existing['name']}' while it has confirmed or pending bookings."

    conn.execute(
        "DELETE FROM rooms WHERE id = ? AND homestay_id = ?",
        (unit_id, homestay_id),
    )
    conn.commit()
    return None
