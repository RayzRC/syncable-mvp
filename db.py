"""Database schema, seeding, and booking validation for SyncAble MVP."""

from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from werkzeug.security import generate_password_hash

BOOKING_SOURCES = ("Agoda", "Airbnb", "WhatsApp", "Walk-in", "Direct")
BOOKING_STATUSES = ("pending", "confirmed", "declined")
DEPOSIT_STATUSES = ("paid", "unpaid")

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
    house_rules TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homestay_id INTEGER NOT NULL REFERENCES homestays(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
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


def get_connection(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and Row factory enabled."""
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str, seed: bool = True) -> None:
    """Create tables and optionally seed Demo Homestay data if empty."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        if seed:
            seed_demo_data(conn)
    finally:
        conn.close()


def seed_demo_data(conn: sqlite3.Connection, anchor_date: date | None = None) -> None:
    """Insert Demo Homestay, 3 rooms, 6 confirmed bookings, and 1 pending request if empty."""
    existing = conn.execute("SELECT COUNT(*) AS cnt FROM homestays").fetchone()["cnt"]
    if existing > 0:
        return

    today = anchor_date or date.today()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO homestays (
            name, slug, location, host_email, password_hash,
            whatsapp_number, deposit_details, house_rules
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Demo Homestay",
            "demo-homestay",
            "Kundasang, Sabah",
            "host@demohomestay.my",
            generate_password_hash("sabah123"),
            "+60198881234",
            "50% deposit via DuitNow / Maybank 5101-2345-6789 (Demo Homestay Sabah)",
            "Check-in 2:00 PM, Check-out 12:00 PM. No smoking indoors. Quiet hours after 10:00 PM.",
        ),
    )
    homestay_id = cur.lastrowid

    rooms_seed = [
        ("Kinabalu View Room", "Queen bed, mountain view balcony", 2, 180, 1),
        ("Tanjung Garden Chalet", "2 Queen beds, private garden patio", 4, 240, 2),
        ("Semporna Loft", "King + 1 single bed, breezy attic", 3, 210, 3),
    ]
    room_ids: list[int] = []
    for name, desc, cap, rate, order in rooms_seed:
        cur.execute(
            """
            INSERT INTO rooms (homestay_id, name, description, capacity, nightly_rate, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (homestay_id, name, desc, cap, rate, order),
        )
        room_ids.append(int(cur.lastrowid))

    def d(offset_days: int) -> str:
        return (today + timedelta(days=offset_days)).isoformat()

    # 6 confirmed bookings + 1 pending request across the 3 rooms
    bookings_seed = [
        # Room 1: Kinabalu View Room
        (room_ids[0], "Aiman Hakim", "+60123456701", d(-3), d(1), "Agoda", "confirmed", "paid", "Early check-in requested"),
        (room_ids[0], "Sarah Lim", "+60168882211", d(4), d(7), "Airbnb", "confirmed", "paid", "Anniversary trip"),
        (room_ids[0], "Dayang Nurul", "+60138765432", d(10), d(13), "Direct", "pending", "unpaid", "Waiting for host confirmation"),
        # Room 2: Tanjung Garden Chalet
        (room_ids[1], "Jason Wong", "+60198112233", d(-1), d(2), "WhatsApp", "confirmed", "paid", "Family of 4"),
        (room_ids[1], "Farah Aziz", "+60175554433", d(5), d(8), "Walk-in", "confirmed", "unpaid", "Pay balance on arrival"),
        # Room 3: Semporna Loft
        (room_ids[2], "Elena Tan", "+601122334455", d(1), d(4), "Direct", "confirmed", "paid", ""),
        (room_ids[2], "Razif Omar", "+60149998877", d(9), d(12), "Agoda", "confirmed", "unpaid", "Late check-in ~8pm"),
    ]

    for room_id, guest_name, guest_phone, check_in, check_out, source, status, deposit_status, notes in bookings_seed:
        cur.execute(
            """
            INSERT INTO bookings (
                homestay_id, room_id, guest_name, guest_phone,
                check_in, check_out, source, status, deposit_status,
                private_token, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            ),
        )

    conn.commit()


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
    """Validate booking fields, date order, and confirmed overlaps, then insert.

    Returns (booking_id, None) on success or (None, error_message) on validation error.
    """
    guest_name = (guest_name or "").strip()
    guest_phone = (guest_phone or "").strip()
    notes = (notes or "").strip()

    if not guest_name:
        return None, "Guest name is required."
    if not guest_phone:
        return None, "Guest phone number is required."

    room = conn.execute(
        "SELECT id, name FROM rooms WHERE id = ? AND homestay_id = ?",
        (room_id, homestay_id),
    ).fetchone()
    if room is None:
        return None, "Selected room was not found for this homestay."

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

    cur = conn.execute(
        """
        INSERT INTO bookings (
            homestay_id, room_id, guest_name, guest_phone,
            check_in, check_out, source, status, deposit_status,
            private_token, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            homestay_id,
            room_id,
            guest_name,
            guest_phone,
            check_in.isoformat(),
            check_out.isoformat(),
            source,
            status,
            deposit_status,
            secrets.token_urlsafe(16),
            notes,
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
