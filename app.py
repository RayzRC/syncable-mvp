"""SyncAble MVP - Booking calendar for small independent homestays in Sabah."""

from __future__ import annotations

import calendar
import os
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any, Callable
from urllib.parse import quote_plus

from flask import (
    Flask,
    flash,
    g,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from db import (
    BOOKING_SOURCES,
    DEPOSIT_STATUSES,
    UNIT_TYPES,
    canonical_malaysian_phone,
    confirm_booking,
    create_unit,
    decline_booking,
    delete_unit,
    find_overlapping_pending_ids,
    format_created_at,
    get_booking_by_token,
    get_connection,
    init_db,
    parse_iso_date,
    update_deposit_status,
    update_homestay_settings,
    update_unit,
    validate_and_create_booking,
)
from i18n import MONTH_NAMES, UNIT_TYPE_LABELS, WEEKDAYS, get_texts, resolve_lang


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)

    default_db_path = os.environ.get(
        "SYNCABLE_DB_PATH",
        os.path.join(app.instance_path, "syncable.db"),
    )
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "syncable-mvp-dev-secret-change-in-prod"),
        DATABASE=default_db_path,
        SEED_DEMO=True,
    )

    if test_config is not None:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    init_db(app.config["DATABASE"], seed=bool(app.config.get("SEED_DEMO", True)))

    def get_db():
        if "db" not in g:
            g.db = get_connection(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_db(_exc: BaseException | None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.before_request
    def load_logged_in_homestay() -> None:
        homestay_id = session.get("homestay_id")
        if homestay_id is None:
            g.homestay = None
        else:
            g.homestay = get_db().execute(
                "SELECT * FROM homestays WHERE id = ?",
                (homestay_id,),
            ).fetchone()
            if g.homestay is None:
                session.clear()

    def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped_view(**kwargs: Any) -> Any:
            if g.homestay is None:
                return redirect(url_for("login"))
            return view(**kwargs)

        return wrapped_view

    def _parse_month_param(raw_month: str | None) -> tuple[int, int]:
        today = date.today()
        if raw_month:
            try:
                parsed = datetime.strptime(raw_month.strip(), "%Y-%m")
                return parsed.year, parsed.month
            except ValueError:
                pass
        return today.year, today.month

    def _shift_month(year: int, month: int, delta: int) -> str:
        total = year * 12 + (month - 1) + delta
        new_year, new_month_zero = divmod(total, 12)
        return f"{new_year:04d}-{new_month_zero + 1:02d}"

    def _build_whatsapp_url(phone: str, message: str) -> str:
        digits = canonical_malaysian_phone(phone)
        if not digits:
            return ""
        return f"https://wa.me/{digits}?text={quote_plus(message)}"

    def _get_guest_lang() -> str:
        raw = (
            request.args.get("lang")
            or request.form.get("lang")
            or request.cookies.get("syncable_lang")
        )
        return resolve_lang(raw)

    def _localize_public_error(err: str, lang: str) -> str:
        if lang != "bm":
            return err
        t = get_texts("bm")
        low = err.lower()
        if "phone" in low or "digits" in low or "+60" in low:
            return t["err_phone"]
        if "past" in low:
            return t["err_past"]
        if "after check-in" in low:
            return t["err_order"]
        if "already booked" in low:
            return t["err_conflict"]
        if "same phone number already exists" in low or "pending request" in low:
            return t["err_duplicate"]
        return err

    def _build_booking_item(
        row: Any,
        *,
        window_start: date,
        window_end_exclusive: date,
        overlapping_pending_ids: set[int],
    ) -> dict[str, Any] | None:
        ci = parse_iso_date(row["check_in"])
        co = parse_iso_date(row["check_out"])
        if ci is None or co is None:
            return None
        vis_start = max(ci, window_start)
        vis_end = min(co, window_end_exclusive)
        start_idx = (vis_start - window_start).days
        end_idx = (vis_end - window_start).days
        if end_idx <= start_idx:
            return None

        status_url = url_for("booking_status", token=row["private_token"], _external=True)
        wa_msg = (
            f"Hi {row['guest_name']}, here is your booking status link for "
            f"{g.homestay['name']} ({row['room_name']}, {row['check_in']} to {row['check_out']}): "
            f"{status_url}"
        )
        return {
            "id": row["id"],
            "room_id": row["room_id"],
            "room_name": row["room_name"],
            "guest_name": row["guest_name"],
            "guest_phone": row["guest_phone"],
            "check_in": row["check_in"],
            "check_out": row["check_out"],
            "check_in_date": ci,
            "check_out_date": co,
            "nights": (co - ci).days,
            "source": row["source"],
            "source_slug": row["source"].lower().replace("-", ""),
            "status": row["status"],
            "deposit_status": row["deposit_status"],
            "notes": row["notes"],
            "created_at_formatted": format_created_at(row["created_at"]),
            "overlaps_other_request": row["status"] == "pending" and row["id"] in overlapping_pending_ids,
            "status_url": status_url,
            "whatsapp_status_url": _build_whatsapp_url(row["guest_phone"], wa_msg),
            "start_idx": start_idx,
            "end_idx": end_idx,
            "col_start": 2 + start_idx,
            "col_end": 2 + end_idx,
            "continues_left": ci < window_start,
            "continues_right": co > window_end_exclusive,
        }

    def _build_calendar_context(
        homestay_id: int,
        *,
        raw_month: str | None = None,
        raw_start: str | None = None,
        form_data: dict[str, str] | None = None,
        form_error: str | None = None,
        open_modal: bool = False,
    ) -> dict[str, Any]:
        db = get_db()
        today = date.today()

        rooms = db.execute(
            """
            SELECT id, name, unit_type, description, capacity, nightly_rate
            FROM rooms
            WHERE homestay_id = ?
            ORDER BY sort_order, id
            """,
            (homestay_id,),
        ).fetchall()

        is_single_unit = len(rooms) == 1
        parsed_start = parse_iso_date(raw_start) if raw_start else None

        if is_single_unit:
            if raw_month:
                year, month = _parse_month_param(raw_month)
            elif parsed_start is not None:
                year, month = parsed_start.year, parsed_start.month
            else:
                year, month = today.year, today.month
            days_in_month = calendar.monthrange(year, month)[1]
            window_start = date(year, month, 1)
            window_end_exclusive = window_start + timedelta(days=days_in_month)
            window_days = days_in_month
        else:
            if parsed_start is not None:
                window_start = parsed_start
            elif raw_month:
                y, m = _parse_month_param(raw_month)
                window_start = date(y, m, 1)
            else:
                window_start = today
            window_days = 14
            window_end_exclusive = window_start + timedelta(days=window_days)
            year, month = window_start.year, window_start.month

        days = []
        for offset in range(window_days):
            d = window_start + timedelta(days=offset)
            days.append(
                {
                    "date": d,
                    "iso": d.isoformat(),
                    "day": d.day,
                    "month_short": d.strftime("%b"),
                    "weekday": d.strftime("%a"),
                    "full_label": d.strftime("%a, %d %b"),
                    "is_weekend": d.weekday() >= 5,
                    "is_today": d == today,
                }
            )

        window_bookings = db.execute(
            """
            SELECT b.*, r.name AS room_name
            FROM bookings b
            JOIN rooms r ON r.id = b.room_id
            WHERE b.homestay_id = ?
              AND b.status != 'declined'
              AND b.check_in < ?
              AND b.check_out > ?
            ORDER BY b.check_in, b.id
            """,
            (homestay_id, window_end_exclusive.isoformat(), window_start.isoformat()),
        ).fetchall()

        overlapping_pending_ids = find_overlapping_pending_ids(db, homestay_id)

        def _host_wa_status_link(row: Any) -> str:
            status_url = url_for("booking_status", token=row["private_token"], _external=True)
            msg = (
                f"Hi {row['guest_name']}, here is your booking status link for "
                f"{g.homestay['name']} ({row['room_name']}, {row['check_in']} to {row['check_out']}): "
                f"{status_url}"
            )
            return _build_whatsapp_url(row["guest_phone"], msg)

        bookings_by_room: dict[int, list[dict[str, Any]]] = {r["id"]: [] for r in rooms}
        for row in window_bookings:
            item = _build_booking_item(
                row,
                window_start=window_start,
                window_end_exclusive=window_end_exclusive,
                overlapping_pending_ids=overlapping_pending_ids,
            )
            if item is not None and row["room_id"] in bookings_by_room:
                bookings_by_room[row["room_id"]].append(item)

        # Assign visual lanes inside each unit row so overlapping pending items never collide
        room_rows: list[dict[str, Any]] = []
        for room in rooms:
            items = bookings_by_room[room["id"]]
            lane_ends: list[int] = []
            for item in items:
                placed_lane = None
                for lane_idx, last_end in enumerate(lane_ends):
                    if item["start_idx"] >= last_end:
                        lane_ends[lane_idx] = item["end_idx"]
                        placed_lane = lane_idx + 1
                        break
                if placed_lane is None:
                    lane_ends.append(item["end_idx"])
                    placed_lane = len(lane_ends)
                item["lane"] = placed_lane

            room_rows.append(
                {
                    "room": room,
                    "bookings": items,
                    "lane_count": max(1, len(lane_ends)),
                }
            )

        # Phone day-list for multi-unit 14-day view
        mobile_days: list[dict[str, Any]] = []
        if not is_single_unit:
            for day_idx, d in enumerate(days):
                units_with_stays: list[dict[str, Any]] = []
                for room in rooms:
                    stays = [
                        item
                        for item in bookings_by_room[room["id"]]
                        if item["start_idx"] <= day_idx < item["end_idx"]
                    ]
                    if stays:
                        units_with_stays.append({"room": room, "stays": stays})
                mobile_days.append(
                    {
                        **d,
                        "units_with_stays": units_with_stays,
                    }
                )

        # 7-column Monday..Sunday month grid for single-unit homestays
        month_weeks: list[list[dict[str, Any] | None]] = []
        if is_single_unit and rooms:
            single_items = bookings_by_room[rooms[0]["id"]]
            cal = calendar.Calendar(firstweekday=0)
            for week in cal.monthdatescalendar(year, month):
                week_cells: list[dict[str, Any] | None] = []
                for d in week:
                    if d.month != month:
                        week_cells.append(None)
                        continue
                    day_stays = []
                    for item in single_items:
                        if item["check_in_date"] <= d < item["check_out_date"]:
                            day_stays.append(
                                {
                                    **item,
                                    "is_first_day": d == item["check_in_date"],
                                    "show_name": (
                                        d == item["check_in_date"]
                                        or (item["check_in_date"] < window_start and d == window_start)
                                    ),
                                }
                            )
                    week_cells.append(
                        {
                            "date": d,
                            "iso": d.isoformat(),
                            "day": d.day,
                            "is_today": d == today,
                            "is_weekend": d.weekday() >= 5,
                            "bookings": day_stays,
                            "has_confirmed": any(s["status"] == "confirmed" for s in day_stays),
                        }
                    )
                month_weeks.append(week_cells)

        # Active & upcoming bookings list (ending today or later): pending requests sorted earliest first
        active_cutoff = today.isoformat()
        upcoming_rows = db.execute(
            """
            SELECT b.*, r.name AS room_name
            FROM bookings b
            JOIN rooms r ON r.id = b.room_id
            WHERE b.homestay_id = ?
              AND b.status != 'declined'
              AND b.check_out >= ?
            ORDER BY
              CASE WHEN b.status = 'pending' THEN 0 ELSE 1 END,
              CASE WHEN b.status = 'pending' THEN b.created_at ELSE b.check_in END ASC,
              b.id ASC
            """,
            (homestay_id, active_cutoff),
        ).fetchall()

        upcoming_bookings = []
        for row in upcoming_rows:
            item = dict(row)
            item["created_at_formatted"] = format_created_at(row["created_at"])
            item["overlaps_other_request"] = row["status"] == "pending" and row["id"] in overlapping_pending_ids
            item["status_url"] = url_for("booking_status", token=row["private_token"], _external=True)
            item["whatsapp_status_url"] = _host_wa_status_link(row)
            upcoming_bookings.append(item)

        pending_count = sum(1 for b in upcoming_bookings if b["status"] == "pending")
        confirmed_month_count = sum(
            1
            for row in window_bookings
            if row["status"] == "confirmed"
        )

        last_day = window_end_exclusive - timedelta(days=1)
        if window_start.year == last_day.year and window_start.month == last_day.month:
            window_label = f"{window_start.strftime('%d')} – {last_day.strftime('%d %b %Y')}"
        elif window_start.year == last_day.year:
            window_label = f"{window_start.strftime('%d %b')} – {last_day.strftime('%d %b %Y')}"
        else:
            window_label = f"{window_start.strftime('%d %b %Y')} – {last_day.strftime('%d %b %Y')}"

        default_form = {
            "room_id": str(rooms[0]["id"]) if rooms else "",
            "guest_name": "",
            "guest_phone": "",
            "check_in": today.isoformat(),
            "check_out": (today + timedelta(days=1)).isoformat(),
            "source": BOOKING_SOURCES[2],  # WhatsApp is common in Sabah
            "status": "confirmed",
            "deposit_status": "unpaid",
            "notes": "",
        }
        if form_data:
            default_form.update(form_data)

        return {
            "homestay": g.homestay,
            "rooms": rooms,
            "is_single_unit": is_single_unit,
            "room_rows": room_rows,
            "days": days,
            "mobile_days": mobile_days,
            "month_weeks": month_weeks,
            "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "days_in_month": window_days,
            "start_param": window_start.isoformat(),
            "prev_2w": (window_start - timedelta(days=14)).isoformat(),
            "next_2w": (window_start + timedelta(days=14)).isoformat(),
            "window_label": window_label,
            "month_param": f"{year:04d}-{month:02d}",
            "month_label": window_start.strftime("%B %Y"),
            "prev_month": _shift_month(year, month, -1),
            "next_month": _shift_month(year, month, 1),
            "today_month": today.strftime("%Y-%m"),
            "today_iso": today.isoformat(),
            "upcoming_bookings": upcoming_bookings,
            "pending_count": pending_count,
            "confirmed_month_count": confirmed_month_count,
            "sources": BOOKING_SOURCES,
            "deposit_statuses": DEPOSIT_STATUSES,
            "form_data": default_form,
            "form_error": form_error,
            "open_modal": open_modal,
        }

    @app.route("/")
    def index():
        if g.homestay is not None:
            return redirect(url_for("host_calendar"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.homestay is not None:
            return redirect(url_for("host_calendar"))

        error = None
        email_value = ""
        if request.method == "POST":
            email_value = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""
            homestay = get_db().execute(
                "SELECT * FROM homestays WHERE LOWER(host_email) = ?",
                (email_value,),
            ).fetchone()

            if homestay is None or not check_password_hash(homestay["password_hash"], password):
                error = "Invalid email or password."
            else:
                session.clear()
                session["homestay_id"] = homestay["id"]
                flash(f"Welcome back, {homestay['name']}!", "success")
                return redirect(url_for("host_calendar"))

        return render_template("login.html", error=error, email_value=email_value), (401 if error else 200)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    def _host_calendar_redirect(homestay_id: int, *, focus_date: date | None = None):
        unit_count = get_db().execute(
            "SELECT COUNT(*) AS cnt FROM rooms WHERE homestay_id = ?",
            (homestay_id,),
        ).fetchone()["cnt"]
        raw_start = (request.form.get("current_start") or "").strip()
        raw_month = (request.form.get("current_month") or "").strip()

        if unit_count == 1:
            if focus_date is not None:
                return redirect(url_for("host_calendar", month=focus_date.strftime("%Y-%m")))
            if raw_month:
                return redirect(url_for("host_calendar", month=raw_month))
            return redirect(url_for("host_calendar"))

        parsed_start = parse_iso_date(raw_start) if raw_start else None
        if focus_date is not None:
            if parsed_start is not None and parsed_start <= focus_date < (parsed_start + timedelta(days=14)):
                return redirect(url_for("host_calendar", start=parsed_start.isoformat()))
            return redirect(url_for("host_calendar", start=focus_date.isoformat()))
        if parsed_start is not None:
            return redirect(url_for("host_calendar", start=parsed_start.isoformat()))
        if raw_month:
            return redirect(url_for("host_calendar", month=raw_month))
        return redirect(url_for("host_calendar"))

    @app.route("/calendar")
    @login_required
    def host_calendar():
        ctx = _build_calendar_context(
            g.homestay["id"],
            raw_month=request.args.get("month"),
            raw_start=request.args.get("start"),
        )
        return render_template("calendar.html", **ctx)

    @app.route("/bookings", methods=["POST"])
    @login_required
    def create_booking():
        raw_room_id = request.form.get("room_id", "").strip()
        try:
            room_id = int(raw_room_id)
        except ValueError:
            room_id = -1

        form_data = {
            "room_id": raw_room_id,
            "guest_name": request.form.get("guest_name", ""),
            "guest_phone": request.form.get("guest_phone", ""),
            "check_in": request.form.get("check_in", ""),
            "check_out": request.form.get("check_out", ""),
            "source": request.form.get("source", "Direct"),
            "status": request.form.get("status", "confirmed"),
            "deposit_status": request.form.get("deposit_status", "unpaid"),
            "notes": request.form.get("notes", ""),
        }

        booking_id, err = validate_and_create_booking(
            get_db(),
            homestay_id=g.homestay["id"],
            room_id=room_id,
            guest_name=form_data["guest_name"],
            guest_phone=form_data["guest_phone"],
            check_in_str=form_data["check_in"],
            check_out_str=form_data["check_out"],
            source=form_data["source"],
            status=form_data["status"],
            deposit_status=form_data["deposit_status"],
            notes=form_data["notes"],
        )

        if err is not None or booking_id is None:
            ctx = _build_calendar_context(
                g.homestay["id"],
                raw_month=request.form.get("current_month"),
                raw_start=request.form.get("current_start"),
                form_data=form_data,
                form_error=err or "Could not save booking.",
                open_modal=True,
            )
            return render_template("calendar.html", **ctx), 400

        ci_date = parse_iso_date(form_data["check_in"])
        flash(
            f"Booking added for {form_data['guest_name'].strip()} "
            f"({form_data['check_in']} to {form_data['check_out']}).",
            "success",
        )
        return _host_calendar_redirect(g.homestay["id"], focus_date=ci_date)

    @app.route("/bookings/<int:booking_id>/confirm", methods=["POST"])
    @login_required
    def host_confirm_booking(booking_id: int):
        updated, err = confirm_booking(
            get_db(),
            homestay_id=g.homestay["id"],
            booking_id=booking_id,
        )
        if err is not None or updated is None:
            flash(err or "Could not confirm booking.", "error")
        else:
            flash(
                f"Confirmed booking for {updated['guest_name']} "
                f"({updated['check_in']} to {updated['check_out']}). Dates are now blocked.",
                "success",
            )
        return _host_calendar_redirect(g.homestay["id"])

    @app.route("/bookings/<int:booking_id>/decline", methods=["POST"])
    @login_required
    def host_decline_booking(booking_id: int):
        updated, err = decline_booking(
            get_db(),
            homestay_id=g.homestay["id"],
            booking_id=booking_id,
        )
        if err is not None or updated is None:
            flash(err or "Could not decline booking.", "error")
        else:
            flash(f"Declined booking request from {updated['guest_name']}.", "info")
        return _host_calendar_redirect(g.homestay["id"])

    @app.route("/bookings/<int:booking_id>/deposit", methods=["POST"])
    @login_required
    def host_update_deposit(booking_id: int):
        new_status = (request.form.get("deposit_status") or "").strip().lower()
        updated, err = update_deposit_status(
            get_db(),
            homestay_id=g.homestay["id"],
            booking_id=booking_id,
            deposit_status=new_status,
        )
        if err is not None or updated is None:
            flash(err or "Could not update deposit status.", "error")
        else:
            flash(
                f"Deposit marked as {updated['deposit_status']} for {updated['guest_name']}.",
                "success",
            )
        return _host_calendar_redirect(g.homestay["id"])

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def host_settings():
        error = None
        form_values = {
            "whatsapp_number": g.homestay["whatsapp_number"],
            "deposit_amount": g.homestay["deposit_amount"],
            "deposit_bank": g.homestay["deposit_bank"],
            "deposit_account": g.homestay["deposit_account"],
            "deposit_instructions": g.homestay["deposit_instructions"],
            "house_rules": g.homestay["house_rules"],
        }

        if request.method == "POST":
            form_values = {
                "whatsapp_number": request.form.get("whatsapp_number", ""),
                "deposit_amount": request.form.get("deposit_amount", ""),
                "deposit_bank": request.form.get("deposit_bank", ""),
                "deposit_account": request.form.get("deposit_account", ""),
                "deposit_instructions": request.form.get("deposit_instructions", ""),
                "house_rules": request.form.get("house_rules", ""),
            }
            error = update_homestay_settings(
                get_db(),
                homestay_id=g.homestay["id"],
                **form_values,
            )
            if error is None:
                flash("Homestay deposit details and house rules saved.", "success")
                return redirect(url_for("host_settings"))

        return render_template(
            "settings.html",
            form_values=form_values,
            error=error,
        ), (400 if error else 200)

    def _get_host_units(homestay_id: int) -> list[Any]:
        return get_db().execute(
            """
            SELECT r.*,
                   (
                       SELECT COUNT(*) FROM bookings b
                       WHERE b.room_id = r.id AND b.status IN ('confirmed', 'pending')
                   ) AS active_bookings_count
            FROM rooms r
            WHERE r.homestay_id = ?
            ORDER BY r.sort_order, r.id
            """,
            (homestay_id,),
        ).fetchall()

    @app.route("/units", methods=["GET"])
    @login_required
    def host_units():
        units = _get_host_units(g.homestay["id"])
        default_add = {
            "name": "",
            "unit_type": UNIT_TYPES[1],
            "nightly_rate": "180",
            "capacity": "2",
            "description": "",
        }
        return render_template(
            "units.html",
            units=units,
            unit_types=UNIT_TYPES,
            add_form=default_add,
            add_error=None,
            edit_form=None,
            edit_error=None,
            editing_id=None,
        )

    @app.route("/units", methods=["POST"])
    @login_required
    def host_create_unit():
        add_form = {
            "name": request.form.get("name", ""),
            "unit_type": request.form.get("unit_type", UNIT_TYPES[1]),
            "nightly_rate": request.form.get("nightly_rate", ""),
            "capacity": request.form.get("capacity", ""),
            "description": request.form.get("description", ""),
        }
        _unit_id, err = create_unit(
            get_db(),
            homestay_id=g.homestay["id"],
            **add_form,
        )
        if err is not None:
            return render_template(
                "units.html",
                units=_get_host_units(g.homestay["id"]),
                unit_types=UNIT_TYPES,
                add_form=add_form,
                add_error=err,
                edit_form=None,
                edit_error=None,
                editing_id=None,
            ), 400

        flash(f"Unit '{add_form['name'].strip()}' added.", "success")
        return redirect(url_for("host_units"))

    @app.route("/units/<int:unit_id>/edit", methods=["POST"])
    @login_required
    def host_edit_unit(unit_id: int):
        edit_form = {
            "name": request.form.get("name", ""),
            "unit_type": request.form.get("unit_type", UNIT_TYPES[1]),
            "nightly_rate": request.form.get("nightly_rate", ""),
            "capacity": request.form.get("capacity", ""),
            "description": request.form.get("description", ""),
        }
        err = update_unit(
            get_db(),
            homestay_id=g.homestay["id"],
            unit_id=unit_id,
            **edit_form,
        )
        if err is not None:
            return render_template(
                "units.html",
                units=_get_host_units(g.homestay["id"]),
                unit_types=UNIT_TYPES,
                add_form={
                    "name": "",
                    "unit_type": UNIT_TYPES[1],
                    "nightly_rate": "180",
                    "capacity": "2",
                    "description": "",
                },
                add_error=None,
                edit_form=edit_form,
                edit_error=err,
                editing_id=unit_id,
            ), 400

        flash(f"Unit '{edit_form['name'].strip()}' updated.", "success")
        return redirect(url_for("host_units"))

    @app.route("/units/<int:unit_id>/delete", methods=["POST"])
    @login_required
    def host_delete_unit(unit_id: int):
        err = delete_unit(
            get_db(),
            homestay_id=g.homestay["id"],
            unit_id=unit_id,
        )
        if err is not None:
            flash(err, "error")
        else:
            flash("Unit deleted.", "info")
        return redirect(url_for("host_units"))

    def _build_public_homestay_context(
        homestay: Any,
        *,
        lang: str = "en",
        selected_room_id: int | None = None,
        year: int | None = None,
        month: int | None = None,
        form_data: dict[str, str] | None = None,
        form_error: str | None = None,
    ) -> dict[str, Any]:
        db = get_db()
        today = date.today()
        if year is None or month is None:
            year, month = today.year, today.month

        t = get_texts(lang)

        rooms = db.execute(
            """
            SELECT id, name, unit_type, description, capacity, nightly_rate
            FROM rooms
            WHERE homestay_id = ?
            ORDER BY sort_order, id
            """,
            (homestay["id"],),
        ).fetchall()

        room_ids = [r["id"] for r in rooms]
        if selected_room_id not in room_ids:
            selected_room_id = room_ids[0] if room_ids else None

        # Only fetch anonymous confirmed date spans — never guest names or phones.
        confirmed_rows = db.execute(
            """
            SELECT room_id, check_in, check_out
            FROM bookings
            WHERE homestay_id = ?
              AND status = 'confirmed'
              AND check_out >= ?
            ORDER BY check_in
            """,
            (homestay["id"], today.isoformat()),
        ).fetchall()

        confirmed_by_room: dict[str, list[dict[str, str]]] = {str(rid): [] for rid in room_ids}
        for row in confirmed_rows:
            rid_key = str(row["room_id"])
            if rid_key in confirmed_by_room:
                confirmed_by_room[rid_key].append(
                    {"check_in": row["check_in"], "check_out": row["check_out"]}
                )

        # Build 7-column calendar weeks (Mon..Sun) for the selected room and month
        cal = calendar.Calendar(firstweekday=0)
        selected_ranges = confirmed_by_room.get(str(selected_room_id), []) if selected_room_id else []
        parsed_ranges = [
            (parse_iso_date(rng["check_in"]), parse_iso_date(rng["check_out"]))
            for rng in selected_ranges
        ]

        weeks: list[list[dict[str, Any] | None]] = []
        for week in cal.monthdatescalendar(year, month):
            row_cells: list[dict[str, Any] | None] = []
            for d in week:
                if d.month != month:
                    row_cells.append(None)
                    continue
                is_past = d < today
                is_booked = any(
                    ci is not None and co is not None and ci <= d < co
                    for ci, co in parsed_ranges
                )
                row_cells.append(
                    {
                        "iso": d.isoformat(),
                        "day": d.day,
                        "is_today": d == today,
                        "is_past": is_past,
                        "is_booked": is_booked,
                        "is_free": (not is_past) and (not is_booked),
                    }
                )
            weeks.append(row_cells)

        default_form = {
            "room_id": str(selected_room_id) if selected_room_id else "",
            "guest_name": "",
            "guest_phone": "",
            "check_in": "",
            "check_out": "",
            "notes": "",
        }
        if form_data:
            default_form.update(form_data)

        host_wa_url = _build_whatsapp_url(
            homestay["whatsapp_number"],
            t["wa_inquiry_prefill"].format(homestay=homestay["name"]),
        )

        deposit_amount = (homestay["deposit_amount"] or "").strip()
        deposit_bank = (homestay["deposit_bank"] or "").strip()
        deposit_account = (homestay["deposit_account"] or "").strip()
        deposit_instructions = (homestay["deposit_instructions"] or "").strip()
        deposit_details = (homestay["deposit_details"] or "").strip()
        has_deposit_info = bool(
            deposit_amount or deposit_bank or deposit_account or deposit_instructions or deposit_details
        )

        return {
            "lang": lang,
            "t": t,
            "unit_type_labels": UNIT_TYPE_LABELS[lang],
            "month_names": MONTH_NAMES[lang],
            "weekdays": WEEKDAYS[lang],
            "public_homestay": {
                "name": homestay["name"],
                "slug": homestay["slug"],
                "location": homestay["location"],
                "deposit_amount": deposit_amount,
                "deposit_bank": deposit_bank,
                "deposit_account": deposit_account,
                "deposit_instructions": deposit_instructions,
                "deposit_details": deposit_details,
                "has_deposit_info": has_deposit_info,
            },
            "host_whatsapp_url": host_wa_url,
            "rooms": rooms,
            "selected_room_id": selected_room_id,
            "weeks": weeks,
            "month_param": f"{year:04d}-{month:02d}",
            "month_label": f"{MONTH_NAMES[lang][month - 1]} {year}",
            "prev_month": _shift_month(year, month, -1),
            "next_month": _shift_month(year, month, 1),
            "today_iso": today.isoformat(),
            "confirmed_by_room": confirmed_by_room,
            "form_data": default_form,
            "form_error": form_error,
        }

    @app.route("/h/<slug>", methods=["GET"])
    def public_homestay(slug: str):
        homestay = get_db().execute(
            """
            SELECT id, name, slug, location, whatsapp_number,
                   deposit_amount, deposit_bank, deposit_account,
                   deposit_instructions, deposit_details
            FROM homestays
            WHERE slug = ?
            """,
            (slug,),
        ).fetchone()
        if homestay is None:
            return render_template("not_found.html"), 404

        lang = _get_guest_lang()
        raw_room = request.args.get("room_id", "").strip()
        try:
            selected_room_id = int(raw_room) if raw_room else None
        except ValueError:
            selected_room_id = None

        year, month = _parse_month_param(request.args.get("month"))
        ctx = _build_public_homestay_context(
            homestay,
            lang=lang,
            selected_room_id=selected_room_id,
            year=year,
            month=month,
        )

        resp = make_response(render_template("public_homestay.html", **ctx))
        if request.args.get("lang") in ("en", "bm"):
            resp.set_cookie("syncable_lang", lang, max_age=60 * 60 * 24 * 30, samesite="Lax")
        return resp

    @app.route("/h/<slug>/book", methods=["POST"])
    def public_request_booking(slug: str):
        homestay = get_db().execute(
            """
            SELECT id, name, slug, location, whatsapp_number,
                   deposit_amount, deposit_bank, deposit_account,
                   deposit_instructions, deposit_details
            FROM homestays
            WHERE slug = ?
            """,
            (slug,),
        ).fetchone()
        if homestay is None:
            return render_template("not_found.html"), 404

        lang = _get_guest_lang()
        raw_room_id = request.form.get("room_id", "").strip()
        try:
            room_id = int(raw_room_id)
        except ValueError:
            room_id = -1

        form_data = {
            "room_id": raw_room_id,
            "guest_name": request.form.get("guest_name", ""),
            "guest_phone": request.form.get("guest_phone", ""),
            "check_in": request.form.get("check_in", ""),
            "check_out": request.form.get("check_out", ""),
            "notes": request.form.get("notes", ""),
        }

        booking_id, err = validate_and_create_booking(
            get_db(),
            homestay_id=homestay["id"],
            room_id=room_id,
            guest_name=form_data["guest_name"],
            guest_phone=form_data["guest_phone"],
            check_in_str=form_data["check_in"],
            check_out_str=form_data["check_out"],
            source="Direct",
            status="pending",
            deposit_status="unpaid",
            notes=form_data["notes"],
            public_mode=True,
        )

        if err is not None or booking_id is None:
            year, month = _parse_month_param(request.form.get("current_month"))
            ctx = _build_public_homestay_context(
                homestay,
                lang=lang,
                selected_room_id=room_id if room_id > 0 else None,
                year=year,
                month=month,
                form_data=form_data,
                form_error=_localize_public_error(err or "Could not send booking request.", lang),
            )
            return render_template("public_homestay.html", **ctx), 400

        token_row = get_db().execute(
            "SELECT private_token FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()
        resp = make_response(
            redirect(
                url_for(
                    "booking_status",
                    token=token_row["private_token"],
                    new=1,
                    lang=lang,
                )
            )
        )
        resp.set_cookie("syncable_lang", lang, max_age=60 * 60 * 24 * 30, samesite="Lax")
        return resp

    @app.route("/status/<token>", methods=["GET"])
    def booking_status(token: str):
        booking = get_booking_by_token(get_db(), token)
        if booking is None:
            return render_template("not_found.html"), 404

        lang = _get_guest_lang()
        t = get_texts(lang)

        ci = parse_iso_date(booking["check_in"])
        co = parse_iso_date(booking["check_out"])
        nights = (co - ci).days if (ci and co) else 0

        wa_message = t["wa_status_prefill"].format(
            homestay=booking["homestay_name"],
            guest=booking["guest_name"],
            room=booking["room_name"],
            check_in=booking["check_in"],
            check_out=booking["check_out"],
        )
        host_wa_url = _build_whatsapp_url(booking["host_whatsapp"], wa_message)

        resp = make_response(
            render_template(
                "booking_status.html",
                booking=booking,
                nights=nights,
                created_at_formatted=format_created_at(booking["created_at"]),
                is_new_request=(request.args.get("new") == "1"),
                host_whatsapp_url=host_wa_url,
                lang=lang,
                t=t,
            )
        )
        if request.args.get("lang") in ("en", "bm"):
            resp.set_cookie("syncable_lang", lang, max_age=60 * 60 * 24 * 30, samesite="Lax")
        return resp

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
