"""SyncAble MVP - Booking calendar for small independent homestays in Sabah."""

from __future__ import annotations

import calendar
import os
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any, Callable

from flask import (
    Flask,
    flash,
    g,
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
    confirm_booking,
    decline_booking,
    get_connection,
    init_db,
    parse_iso_date,
    validate_and_create_booking,
)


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

    def _build_calendar_context(
        homestay_id: int,
        year: int,
        month: int,
        *,
        form_data: dict[str, str] | None = None,
        form_error: str | None = None,
        open_modal: bool = False,
    ) -> dict[str, Any]:
        db = get_db()
        today = date.today()
        days_in_month = calendar.monthrange(year, month)[1]
        month_start = date(year, month, 1)
        month_end_exclusive = month_start + timedelta(days=days_in_month)

        days = []
        for day_num in range(1, days_in_month + 1):
            d = date(year, month, day_num)
            days.append(
                {
                    "date": d,
                    "iso": d.isoformat(),
                    "day": day_num,
                    "weekday": d.strftime("%a"),
                    "is_weekend": d.weekday() >= 5,
                    "is_today": d == today,
                }
            )

        rooms = db.execute(
            """
            SELECT id, name, description, capacity, nightly_rate
            FROM rooms
            WHERE homestay_id = ?
            ORDER BY sort_order, id
            """,
            (homestay_id,),
        ).fetchall()

        month_bookings = db.execute(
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
            (homestay_id, month_end_exclusive.isoformat(), month_start.isoformat()),
        ).fetchall()

        bookings_by_room: dict[int, list[dict[str, Any]]] = {r["id"]: [] for r in rooms}
        for row in month_bookings:
            ci = parse_iso_date(row["check_in"])
            co = parse_iso_date(row["check_out"])
            if ci is None or co is None:
                continue
            vis_start = max(ci, month_start)
            vis_end = min(co, month_end_exclusive)
            start_idx = (vis_start - month_start).days
            end_idx = (vis_end - month_start).days
            if end_idx <= start_idx:
                continue

            bookings_by_room[row["room_id"]].append(
                {
                    "id": row["id"],
                    "room_id": row["room_id"],
                    "room_name": row["room_name"],
                    "guest_name": row["guest_name"],
                    "guest_phone": row["guest_phone"],
                    "check_in": row["check_in"],
                    "check_out": row["check_out"],
                    "nights": (co - ci).days,
                    "source": row["source"],
                    "source_slug": row["source"].lower().replace("-", ""),
                    "status": row["status"],
                    "deposit_status": row["deposit_status"],
                    "notes": row["notes"],
                    "start_idx": start_idx,
                    "end_idx": end_idx,
                    "col_start": 2 + start_idx,
                    "col_end": 2 + end_idx,
                    "continues_left": ci < month_start,
                    "continues_right": co > month_end_exclusive,
                }
            )

        # Assign visual lanes inside each room row so overlapping pending items never collide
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

        # Upcoming / recent bookings list for mobile quick view & pending visibility
        recent_cutoff = (today - timedelta(days=7)).isoformat()
        upcoming_bookings = db.execute(
            """
            SELECT b.*, r.name AS room_name
            FROM bookings b
            JOIN rooms r ON r.id = b.room_id
            WHERE b.homestay_id = ?
              AND b.status != 'declined'
              AND b.check_out >= ?
            ORDER BY
              CASE WHEN b.status = 'pending' THEN 0 ELSE 1 END,
              b.check_in,
              b.id
            """,
            (homestay_id, recent_cutoff),
        ).fetchall()

        pending_count = sum(1 for b in upcoming_bookings if b["status"] == "pending")
        confirmed_month_count = sum(
            1
            for row in month_bookings
            if row["status"] == "confirmed"
        )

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
            "room_rows": room_rows,
            "days": days,
            "days_in_month": days_in_month,
            "month_param": f"{year:04d}-{month:02d}",
            "month_label": month_start.strftime("%B %Y"),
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

    @app.route("/calendar")
    @login_required
    def host_calendar():
        year, month = _parse_month_param(request.args.get("month"))
        ctx = _build_calendar_context(g.homestay["id"], year, month)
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
            year, month = _parse_month_param(request.form.get("current_month"))
            ctx = _build_calendar_context(
                g.homestay["id"],
                year,
                month,
                form_data=form_data,
                form_error=err or "Could not save booking.",
                open_modal=True,
            )
            return render_template("calendar.html", **ctx), 400

        ci_date = parse_iso_date(form_data["check_in"])
        target_month = ci_date.strftime("%Y-%m") if ci_date else request.form.get("current_month")
        flash(
            f"Booking added for {form_data['guest_name'].strip()} "
            f"({form_data['check_in']} to {form_data['check_out']}).",
            "success",
        )
        return redirect(url_for("host_calendar", month=target_month))

    @app.route("/bookings/<int:booking_id>/confirm", methods=["POST"])
    @login_required
    def host_confirm_booking(booking_id: int):
        updated, err = confirm_booking(
            get_db(),
            homestay_id=g.homestay["id"],
            booking_id=booking_id,
        )
        target_month = request.form.get("current_month") or date.today().strftime("%Y-%m")
        if err is not None or updated is None:
            flash(err or "Could not confirm booking.", "error")
        else:
            ci_date = parse_iso_date(updated["check_in"])
            if ci_date and not request.form.get("current_month"):
                target_month = ci_date.strftime("%Y-%m")
            flash(
                f"Confirmed booking for {updated['guest_name']} "
                f"({updated['check_in']} to {updated['check_out']}). Dates are now blocked.",
                "success",
            )
        return redirect(url_for("host_calendar", month=target_month))

    @app.route("/bookings/<int:booking_id>/decline", methods=["POST"])
    @login_required
    def host_decline_booking(booking_id: int):
        updated, err = decline_booking(
            get_db(),
            homestay_id=g.homestay["id"],
            booking_id=booking_id,
        )
        target_month = request.form.get("current_month") or date.today().strftime("%Y-%m")
        if err is not None or updated is None:
            flash(err or "Could not decline booking.", "error")
        else:
            flash(f"Declined booking request from {updated['guest_name']}.", "info")
        return redirect(url_for("host_calendar", month=target_month))

    def _build_public_homestay_context(
        homestay: Any,
        *,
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

        rooms = db.execute(
            """
            SELECT id, name, description, capacity, nightly_rate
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

        month_start = date(year, month, 1)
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

        return {
            "public_homestay": {
                "name": homestay["name"],
                "slug": homestay["slug"],
                "location": homestay["location"],
            },
            "rooms": rooms,
            "selected_room_id": selected_room_id,
            "weeks": weeks,
            "month_param": f"{year:04d}-{month:02d}",
            "month_label": month_start.strftime("%B %Y"),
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
            "SELECT id, name, slug, location FROM homestays WHERE slug = ?",
            (slug,),
        ).fetchone()
        if homestay is None:
            return render_template("not_found.html"), 404

        raw_room = request.args.get("room_id", "").strip()
        try:
            selected_room_id = int(raw_room) if raw_room else None
        except ValueError:
            selected_room_id = None

        year, month = _parse_month_param(request.args.get("month"))
        ctx = _build_public_homestay_context(
            homestay,
            selected_room_id=selected_room_id,
            year=year,
            month=month,
        )

        requested_summary = None
        if request.args.get("requested") == "1":
            ci = request.args.get("ci", "")
            co = request.args.get("co", "")
            room_match = next(
                (r for r in ctx["rooms"] if str(r["id"]) == request.args.get("room_id", "")),
                None,
            )
            requested_summary = {
                "room_name": room_match["name"] if room_match else "Selected room",
                "check_in": ci,
                "check_out": co,
            }

        return render_template(
            "public_homestay.html",
            requested_summary=requested_summary,
            **ctx,
        )

    @app.route("/h/<slug>/book", methods=["POST"])
    def public_request_booking(slug: str):
        homestay = get_db().execute(
            "SELECT id, name, slug, location FROM homestays WHERE slug = ?",
            (slug,),
        ).fetchone()
        if homestay is None:
            return render_template("not_found.html"), 404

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
                selected_room_id=room_id if room_id > 0 else None,
                year=year,
                month=month,
                form_data=form_data,
                form_error=err or "Could not send booking request.",
            )
            return render_template("public_homestay.html", requested_summary=None, **ctx), 400

        ci_date = parse_iso_date(form_data["check_in"])
        target_month = ci_date.strftime("%Y-%m") if ci_date else request.form.get("current_month")
        return redirect(
            url_for(
                "public_homestay",
                slug=slug,
                room_id=room_id,
                month=target_month,
                requested=1,
                ci=form_data["check_in"],
                co=form_data["check_out"],
            )
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
