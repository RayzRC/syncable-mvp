"""Automated tests for SyncAble MVP Stage 1."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, timedelta

from app import create_app
from db import get_connection


class SyncAbleStage1Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_syncable.db")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": self.db_path,
                "SECRET_KEY": "test-secret",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _login(self, email: str = "host@demohomestay.my", password: str = "sabah123"):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )

    def test_seed_demo_homestay_counts(self) -> None:
        conn = get_connection(self.db_path)
        try:
            homestays = conn.execute("SELECT * FROM homestays ORDER BY id").fetchall()
            rooms = conn.execute("SELECT * FROM rooms ORDER BY id").fetchall()
            confirmed = conn.execute(
                "SELECT * FROM bookings WHERE status = 'confirmed'"
            ).fetchall()
            pending = conn.execute(
                "SELECT * FROM bookings WHERE status = 'pending'"
            ).fetchall()
            tokens = conn.execute(
                "SELECT DISTINCT private_token FROM bookings"
            ).fetchall()
            demo_units = conn.execute(
                "SELECT * FROM rooms WHERE homestay_id = ?", (homestays[0]["id"],)
            ).fetchall()
            kampung_units = conn.execute(
                "SELECT * FROM rooms WHERE homestay_id = ?", (homestays[1]["id"],)
            ).fetchall()
        finally:
            conn.close()

        self.assertEqual(len(homestays), 2)
        self.assertEqual(homestays[0]["name"], "Demo Homestay")
        self.assertEqual(homestays[1]["name"], "Rumah Tamu Kampung")
        self.assertEqual(len(demo_units), 3)
        self.assertEqual(len(kampung_units), 1)
        self.assertEqual(kampung_units[0]["unit_type"], "Whole house")
        self.assertEqual(len(rooms), 4)
        self.assertEqual(len(confirmed), 8)
        self.assertEqual(len(pending), 1)
        self.assertEqual(len(tokens), 9)

    def test_auth_required_and_login_logout(self) -> None:
        resp = self.client.get("/calendar", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.headers["Location"])

        bad_login = self._login(password="wrongpass")
        self.assertEqual(bad_login.status_code, 401)
        self.assertIn(b"Invalid email or password", bad_login.data)

        ok_login = self._login()
        self.assertEqual(ok_login.status_code, 302)
        self.assertIn("/calendar", ok_login.headers["Location"])

        cal = self.client.get("/calendar")
        self.assertEqual(cal.status_code, 200)
        self.assertIn(b"Demo Homestay", cal.data)
        self.assertIn(b"Kinabalu View Room", cal.data)
        self.assertIn(b"Tanjung Garden Chalet", cal.data)
        self.assertIn(b"Semporna Loft", cal.data)
        self.assertIn(b"Dayang Nurul", cal.data)

        logout_resp = self.client.post("/logout", follow_redirects=False)
        self.assertEqual(logout_resp.status_code, 302)
        after_logout = self.client.get("/calendar", follow_redirects=False)
        self.assertEqual(after_logout.status_code, 302)

    def test_manual_booking_success_and_month_navigation(self) -> None:
        self._login()
        conn = get_connection(self.db_path)
        room_id = conn.execute(
            "SELECT id FROM rooms ORDER BY sort_order LIMIT 1"
        ).fetchone()["id"]
        conn.close()

        target_ci = (date.today() + timedelta(days=40)).isoformat()
        target_co = (date.today() + timedelta(days=43)).isoformat()

        resp = self.client.post(
            "/bookings",
            data={
                "room_id": str(room_id),
                "guest_name": "Amirah Rosli",
                "guest_phone": "+60198887766",
                "check_in": target_ci,
                "check_out": target_co,
                "source": "WhatsApp",
                "status": "confirmed",
                "deposit_status": "paid",
                "notes": "Sea view requested",
                "current_month": date.today().strftime("%Y-%m"),
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Amirah Rosli", resp.data)
        self.assertIn(b"+60198887766", resp.data)
        self.assertIn(b"WhatsApp", resp.data)

    def test_rejects_checkout_not_after_checkin(self) -> None:
        self._login()
        conn = get_connection(self.db_path)
        room_id = conn.execute(
            "SELECT id FROM rooms ORDER BY sort_order LIMIT 1"
        ).fetchone()["id"]
        conn.close()

        same_day = (date.today() + timedelta(days=25)).isoformat()
        resp = self.client.post(
            "/bookings",
            data={
                "room_id": str(room_id),
                "guest_name": "Test Guest",
                "guest_phone": "+60123456789",
                "check_in": same_day,
                "check_out": same_day,
                "source": "Direct",
                "status": "confirmed",
                "deposit_status": "unpaid",
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn(b"Check-out date must be after check-in date", resp.data)

    def test_rejects_overlapping_confirmed_booking_but_allows_same_day_turnover(self) -> None:
        self._login()
        conn = get_connection(self.db_path)
        room_id = conn.execute(
            "SELECT id FROM rooms ORDER BY sort_order LIMIT 1"
        ).fetchone()["id"]
        conn.close()

        # Seeded booking on room 1 is today+4 to today+7
        ci_overlap = (date.today() + timedelta(days=5)).isoformat()
        co_overlap = (date.today() + timedelta(days=8)).isoformat()
        overlap_resp = self.client.post(
            "/bookings",
            data={
                "room_id": str(room_id),
                "guest_name": "Overlap Guest",
                "guest_phone": "+60111222333",
                "check_in": ci_overlap,
                "check_out": co_overlap,
                "source": "Agoda",
                "status": "confirmed",
                "deposit_status": "unpaid",
            },
        )
        self.assertEqual(overlap_resp.status_code, 400)
        self.assertIn(b"Dates overlap with confirmed booking", overlap_resp.data)

        # Same-day turnover: check-in on today+7 (when previous guest checks out)
        ci_turnover = (date.today() + timedelta(days=7)).isoformat()
        co_turnover = (date.today() + timedelta(days=9)).isoformat()
        turnover_resp = self.client.post(
            "/bookings",
            data={
                "room_id": str(room_id),
                "guest_name": "Turnover Guest",
                "guest_phone": "+60111222444",
                "check_in": ci_turnover,
                "check_out": co_turnover,
                "source": "Walk-in",
                "status": "confirmed",
                "deposit_status": "paid",
            },
            follow_redirects=True,
        )
        self.assertEqual(turnover_resp.status_code, 200)
        self.assertIn(b"Turnover Guest", turnover_resp.data)

    def test_public_page_hides_guest_names_and_phones(self) -> None:
        resp = self.client.get("/h/demo-homestay")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Demo Homestay", resp.data)
        self.assertIn(b"Kinabalu View Room", resp.data)
        # Guest names and phone numbers must NEVER appear on public pages
        self.assertNotIn(b"Aiman Hakim", resp.data)
        self.assertNotIn(b"+60123456701", resp.data)
        self.assertNotIn(b"Dayang Nurul", resp.data)
        self.assertNotIn(b"+60138765432", resp.data)

        missing = self.client.get("/h/nonexistent-homestay")
        self.assertEqual(missing.status_code, 404)

    def test_public_booking_request_pending_and_refuses_overlap_and_past(self) -> None:
        conn = get_connection(self.db_path)
        room_id = conn.execute(
            "SELECT id FROM rooms ORDER BY sort_order LIMIT 1"
        ).fetchone()["id"]
        conn.close()

        # Overlapping confirmed booking (today+4 to today+7 on room 1) must be refused without leaking guest info
        overlap_resp = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Public Overlap",
                "guest_phone": "+60190001111",
                "check_in": (date.today() + timedelta(days=5)).isoformat(),
                "check_out": (date.today() + timedelta(days=7)).isoformat(),
            },
        )
        self.assertEqual(overlap_resp.status_code, 400)
        self.assertIn(b"already booked", overlap_resp.data)
        self.assertNotIn(b"Sarah Lim", overlap_resp.data)
        self.assertNotIn(b"+60168882211", overlap_resp.data)

        # Past check-in refused
        past_resp = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Past Guest",
                "guest_phone": "+60190001112",
                "check_in": (date.today() - timedelta(days=2)).isoformat(),
                "check_out": date.today().isoformat(),
            },
        )
        self.assertEqual(past_resp.status_code, 400)
        self.assertIn(b"cannot be in the past", past_resp.data)

        # Free dates create a pending Direct request and redirect to private status page
        free_ci = (date.today() + timedelta(days=20)).isoformat()
        free_co = (date.today() + timedelta(days=23)).isoformat()
        ok_resp = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Public Guest Ali",
                "guest_phone": "+6019-000 9999",
                "check_in": free_ci,
                "check_out": free_co,
                "notes": "Arriving late",
            },
            follow_redirects=False,
        )
        self.assertEqual(ok_resp.status_code, 302)
        self.assertIn("/status/", ok_resp.headers["Location"])

        status_resp = self.client.get(ok_resp.headers["Location"])
        self.assertEqual(status_resp.status_code, 200)
        self.assertIn(b"Pending", status_resp.data)
        self.assertIn(b"Public Guest Ali", status_resp.data)
        # Deposit details and house rules must NOT show until confirmed
        self.assertNotIn(b"5101-2345-6789", status_resp.data)
        # Guest phone must NOT be reflected on public/status page
        self.assertNotIn(b"+60190009999", status_resp.data)

        conn = get_connection(self.db_path)
        saved = conn.execute(
            "SELECT * FROM bookings WHERE guest_name = 'Public Guest Ali'"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(saved)
        self.assertEqual(saved["status"], "pending")
        self.assertEqual(saved["source"], "Direct")
        self.assertEqual(saved["deposit_status"], "unpaid")
        self.assertEqual(saved["guest_phone"], "+60190009999")

    def test_host_confirm_blocks_dates_and_decline_keeps_free(self) -> None:
        conn = get_connection(self.db_path)
        room_id = conn.execute(
            "SELECT id FROM rooms ORDER BY sort_order LIMIT 1"
        ).fetchone()["id"]
        conn.close()

        ci = (date.today() + timedelta(days=30)).isoformat()
        co = (date.today() + timedelta(days=33)).isoformat()

        # Two competing pending requests for overlapping dates
        self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Pending One",
                "guest_phone": "+60191110001",
                "check_in": ci,
                "check_out": co,
            },
        )
        self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Pending Two",
                "guest_phone": "+60191110002",
                "check_in": (date.today() + timedelta(days=31)).isoformat(),
                "check_out": (date.today() + timedelta(days=34)).isoformat(),
            },
        )

        conn = get_connection(self.db_path)
        req1 = conn.execute("SELECT id FROM bookings WHERE guest_name = 'Pending One'").fetchone()
        req2 = conn.execute("SELECT id FROM bookings WHERE guest_name = 'Pending Two'").fetchone()
        conn.close()

        # Unauthenticated confirm must redirect to login
        unauth = self.client.post(f"/bookings/{req1['id']}/confirm", follow_redirects=False)
        self.assertEqual(unauth.status_code, 302)
        self.assertIn("/login", unauth.headers["Location"])

        # Host logs in, sees guest phone numbers, and confirms Pending One
        self._login()
        cal = self.client.get("/calendar")
        self.assertIn(b"+60191110001", cal.data)
        self.assertIn(b"+60191110002", cal.data)

        confirm1 = self.client.post(
            f"/bookings/{req1['id']}/confirm",
            follow_redirects=True,
        )
        self.assertEqual(confirm1.status_code, 200)
        self.assertIn(b"Confirmed booking for Pending One", confirm1.data)

        # Trying to confirm overlapping Pending Two must be refused
        confirm2 = self.client.post(
            f"/bookings/{req2['id']}/confirm",
            follow_redirects=True,
        )
        self.assertEqual(confirm2.status_code, 200)
        self.assertIn(b"Cannot confirm Pending Two", confirm2.data)

        # New public request for those now-confirmed dates must be refused
        blocked_public = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Late Comer",
                "guest_phone": "+60191110003",
                "check_in": ci,
                "check_out": co,
            },
        )
        self.assertEqual(blocked_public.status_code, 400)
        self.assertIn(b"already booked", blocked_public.data)

        # Host declines Pending Two cleanly
        decline2 = self.client.post(
            f"/bookings/{req2['id']}/decline",
            follow_redirects=True,
        )
        self.assertEqual(decline2.status_code, 200)
        self.assertIn(b"Declined booking request from Pending Two", decline2.data)

        conn = get_connection(self.db_path)
        s1 = conn.execute("SELECT status FROM bookings WHERE id = ?", (req1["id"],)).fetchone()["status"]
        s2 = conn.execute("SELECT status FROM bookings WHERE id = ?", (req2["id"],)).fetchone()["status"]
        conn.close()
        self.assertEqual(s1, "confirmed")
        self.assertEqual(s2, "declined")

    def test_malaysian_phone_validation_on_host_and_guest_forms(self) -> None:
        conn = get_connection(self.db_path)
        room_id = conn.execute("SELECT id FROM rooms ORDER BY sort_order LIMIT 1").fetchone()["id"]
        conn.close()

        ci = (date.today() + timedelta(days=40)).isoformat()
        co = (date.today() + timedelta(days=42)).isoformat()

        invalid_phones = ["12345", "abc123456", "+14155551234", "01234567890123", "555123456"]
        for bad in invalid_phones:
            guest_resp = self.client.post(
                "/h/demo-homestay/book",
                data={
                    "room_id": str(room_id),
                    "guest_name": "Bad Phone Guest",
                    "guest_phone": bad,
                    "check_in": ci,
                    "check_out": co,
                },
            )
            self.assertEqual(guest_resp.status_code, 400, f"Guest accepted invalid phone: {bad}")

        self._login()
        for bad in invalid_phones:
            host_resp = self.client.post(
                "/bookings",
                data={
                    "room_id": str(room_id),
                    "guest_name": "Bad Phone Host",
                    "guest_phone": bad,
                    "check_in": ci,
                    "check_out": co,
                    "source": "WhatsApp",
                    "status": "confirmed",
                    "deposit_status": "unpaid",
                },
            )
            self.assertEqual(host_resp.status_code, 400, f"Host accepted invalid phone: {bad}")

        # Valid 9-digit Sabah landline / formatted number with spaces & dashes
        ok_resp = self.client.post(
            "/bookings",
            data={
                "room_id": str(room_id),
                "guest_name": "Sabah Local",
                "guest_phone": "088-123 456",
                "check_in": ci,
                "check_out": co,
                "source": "Walk-in",
                "status": "confirmed",
                "deposit_status": "paid",
            },
            follow_redirects=False,
        )
        self.assertEqual(ok_resp.status_code, 302)
        conn = get_connection(self.db_path)
        saved = conn.execute("SELECT guest_phone FROM bookings WHERE guest_name = 'Sabah Local'").fetchone()
        conn.close()
        self.assertEqual(saved["guest_phone"], "088123456")

    def test_pending_order_created_at_overlap_note_and_duplicate_block(self) -> None:
        conn = get_connection(self.db_path)
        room_id = conn.execute("SELECT id FROM rooms ORDER BY sort_order LIMIT 1").fetchone()["id"]
        conn.close()

        ci1 = (date.today() + timedelta(days=50)).isoformat()
        co1 = (date.today() + timedelta(days=53)).isoformat()
        ci2 = (date.today() + timedelta(days=51)).isoformat()
        co2 = (date.today() + timedelta(days=54)).isoformat()

        # Guest 1 asks first
        first = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "First Asker",
                "guest_phone": "012-345 6789",
                "check_in": ci1,
                "check_out": co1,
            },
        )
        self.assertEqual(first.status_code, 302)

        # Duplicate pending request by same guest (with +60 format) for same room & dates must be refused
        dup = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "First Asker",
                "guest_phone": "+60123456789",
                "check_in": ci1,
                "check_out": co1,
            },
        )
        self.assertEqual(dup.status_code, 400)
        self.assertIn(b"already exists", dup.data)

        # Force earlier created_at on First Asker vs Second Asker to verify earliest-first sorting deterministically
        second = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Second Asker",
                "guest_phone": "0198887777",
                "check_in": ci2,
                "check_out": co2,
            },
        )
        self.assertEqual(second.status_code, 302)

        conn = get_connection(self.db_path)
        conn.execute(
            "UPDATE bookings SET created_at = '2026-12-06 10:00:00' WHERE guest_name = 'First Asker'"
        )
        conn.execute(
            "UPDATE bookings SET created_at = '2026-12-06 11:00:00' WHERE guest_name = 'Second Asker'"
        )
        conn.commit()
        conn.close()

        self._login()
        cal = self.client.get("/calendar")
        html = cal.data.decode("utf-8")
        self.assertIn("Requested on", html)
        self.assertIn("Overlaps with another request", html)
        self.assertLess(html.index("First Asker"), html.index("Second Asker"))

    def test_stage3_status_page_settings_deposit_whatsapp_and_bilingual(self) -> None:
        conn = get_connection(self.db_path)
        room_id = conn.execute("SELECT id FROM rooms ORDER BY sort_order LIMIT 1").fetchone()["id"]
        conn.close()

        ci = (date.today() + timedelta(days=60)).isoformat()
        co = (date.today() + timedelta(days=62)).isoformat()

        req = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Status Guest",
                "guest_phone": "0138889999",
                "check_in": ci,
                "check_out": co,
                "lang": "en",
            },
            follow_redirects=False,
        )
        self.assertEqual(req.status_code, 302)
        status_location = req.headers["Location"]

        # BM switch on public homestay and private status page
        bm_pub = self.client.get("/h/demo-homestay?lang=bm")
        self.assertEqual(bm_pub.status_code, 200)
        self.assertIn("1. Pilih Unit".encode("utf-8"), bm_pub.data)
        self.assertIn(b"https://wa.me/60198881234", bm_pub.data)

        bm_status_pending = self.client.get(status_location.replace("lang=en", "lang=bm"))
        self.assertEqual(bm_status_pending.status_code, 200)
        self.assertIn("Menunggu Pengesahan".encode("utf-8"), bm_status_pending.data)
        self.assertNotIn(b"5101-2345-6789", bm_status_pending.data)

        # Invalid token returns 404
        self.assertEqual(self.client.get("/status/does-not-exist").status_code, 404)

        # Host updates settings, confirms booking, marks deposit paid, and sees WhatsApp link
        self._login()
        bad_settings = self.client.post(
            "/settings",
            data={
                "whatsapp_number": "123",
                "deposit_amount": "RM 150",
                "deposit_bank": "CIMB",
                "deposit_account": "8001-2222-3333",
                "deposit_instructions": "WhatsApp receipt",
                "house_rules": "Quiet after 10pm.",
            },
        )
        self.assertEqual(bad_settings.status_code, 400)

        good_settings = self.client.post(
            "/settings",
            data={
                "whatsapp_number": "019-777 8899",
                "deposit_amount": "RM 150 flat deposit",
                "deposit_bank": "CIMB Clicks",
                "deposit_account": "8001-2222-3333 (Demo Sabah)",
                "deposit_instructions": "Send receipt on WhatsApp before 6pm.",
                "house_rules": "No pets. Check-in 2pm.",
            },
            follow_redirects=True,
        )
        self.assertEqual(good_settings.status_code, 200)
        self.assertIn(b"saved", good_settings.data)

        conn = get_connection(self.db_path)
        booking = conn.execute(
            "SELECT id, private_token FROM bookings WHERE guest_name = 'Status Guest'"
        ).fetchone()
        conn.close()

        self.client.post(f"/bookings/{booking['id']}/confirm")
        self.client.post(
            f"/bookings/{booking['id']}/deposit",
            data={"deposit_status": "paid"},
        )

        # Host calendar shows WhatsApp status link for guest
        cal = self.client.get("/calendar")
        self.assertIn(b"https://wa.me/60138889999", cal.data)
        self.assertIn(booking["private_token"].encode("utf-8"), cal.data)

        # Confirmed private status page now shows updated deposit details, paid status, house rules, and new WA
        confirmed_en = self.client.get(f"/status/{booking['private_token']}?lang=en")
        self.assertEqual(confirmed_en.status_code, 200)
        self.assertIn(b"Confirmed", confirmed_en.data)
        self.assertIn(b"Deposit Status:\n        Paid", confirmed_en.data)
        self.assertIn(b"RM 150 flat deposit", confirmed_en.data)
        self.assertIn(b"CIMB Clicks", confirmed_en.data)
        self.assertIn(b"8001-2222-3333 (Demo Sabah)", confirmed_en.data)
        self.assertIn(b"No pets. Check-in 2pm.", confirmed_en.data)
        self.assertIn(b"https://wa.me/60197778899", confirmed_en.data)
        self.assertNotIn(b"0138889999", confirmed_en.data)

        confirmed_bm = self.client.get(f"/status/{booking['private_token']}?lang=bm")
        self.assertEqual(confirmed_bm.status_code, 200)
        self.assertIn(b"Maklumat Deposit", confirmed_bm.data)
        self.assertIn(b"Peraturan Rumah", confirmed_bm.data)
        self.assertIn(b"Sudah Dibayar", confirmed_bm.data)

    def test_my_units_add_edit_delete_and_guards(self) -> None:
        # Unauthenticated access redirects to login
        unauth = self.client.get("/units", follow_redirects=False)
        self.assertEqual(unauth.status_code, 302)
        self.assertIn("/login", unauth.headers["Location"])

        self._login()
        page = self.client.get("/units")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"My Units", page.data)
        self.assertIn(b"Kinabalu View Room", page.data)

        # Invalid add (negative price / invalid type) returns 400
        bad_add = self.client.post(
            "/units",
            data={
                "name": "Bad Unit",
                "unit_type": "Whole house",
                "nightly_rate": "-10",
                "capacity": "2",
                "description": "Invalid price",
            },
        )
        self.assertEqual(bad_add.status_code, 400)
        self.assertIn(b"cannot be negative", bad_add.data)

        # Valid add
        ok_add = self.client.post(
            "/units",
            data={
                "name": "Bamboo River Chalet",
                "unit_type": "Chalet",
                "nightly_rate": "260",
                "capacity": "4",
                "description": "Riverside deck",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok_add.status_code, 200)
        self.assertIn(b"Bamboo River Chalet", ok_add.data)

        conn = get_connection(self.db_path)
        new_unit = conn.execute(
            "SELECT * FROM rooms WHERE name = 'Bamboo River Chalet'"
        ).fetchone()
        existing_booked_unit = conn.execute(
            "SELECT id FROM rooms WHERE name = 'Kinabalu View Room'"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(new_unit)
        self.assertEqual(new_unit["unit_type"], "Chalet")
        self.assertEqual(new_unit["nightly_rate"], 260)
        self.assertEqual(new_unit["capacity"], 4)

        # Invalid edit preserves edit panel and returns 400
        bad_edit = self.client.post(
            f"/units/{new_unit['id']}/edit",
            data={
                "name": "",
                "unit_type": "Whole house",
                "nightly_rate": "300",
                "capacity": "6",
                "description": "Updated",
            },
        )
        self.assertEqual(bad_edit.status_code, 400)
        self.assertIn(b"Unit name is required", bad_edit.data)

        # Valid edit
        ok_edit = self.client.post(
            f"/units/{new_unit['id']}/edit",
            data={
                "name": "Bamboo Villa",
                "unit_type": "Whole house",
                "nightly_rate": "320",
                "capacity": "6",
                "description": "Entire riverside villa",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok_edit.status_code, 200)
        self.assertIn(b"Bamboo Villa", ok_edit.data)
        self.assertIn(b"Whole house", ok_edit.data)

        # Cannot delete a unit with active bookings
        del_booked = self.client.post(
            f"/units/{existing_booked_unit['id']}/delete",
            follow_redirects=True,
        )
        self.assertEqual(del_booked.status_code, 200)
        self.assertIn(b"while it has confirmed or pending bookings", del_booked.data)

        # Can delete the newly added unit with no bookings
        del_new = self.client.post(
            f"/units/{new_unit['id']}/delete",
            follow_redirects=True,
        )
        self.assertEqual(del_new.status_code, 200)
        self.assertIn(b"Unit deleted", del_new.data)

    def test_single_unit_homestay_skips_picker_and_kampung_login(self) -> None:
        # Guest page for Rumah Tamu Kampung (1 whole-house unit) skips unit picker
        pub = self.client.get("/h/rumah-tamu-kampung")
        self.assertEqual(pub.status_code, 200)
        self.assertIn(b"Rumah Tamu Kampung", pub.data)
        self.assertIn(b"Rumah Kampung (3 Bedrooms)", pub.data)
        self.assertIn(b"Whole house", pub.data)
        self.assertNotIn(b"1. Pick a Unit", pub.data)
        self.assertNotIn(b"roomPickerGrid", pub.data)
        self.assertIn(b"Request Booking", pub.data)
        # Never expose seeded guest names/phones on public page
        self.assertNotIn(b"Noraini Salleh", pub.data)
        self.assertNotIn(b"+60198884411", pub.data)

        # BM mode also skips unit picker
        pub_bm = self.client.get("/h/rumah-tamu-kampung?lang=bm")
        self.assertEqual(pub_bm.status_code, 200)
        self.assertNotIn(b"1. Pilih Unit", pub_bm.data)
        self.assertIn(b"Rumah sebuah", pub_bm.data)
        self.assertIn(b"Mohon Tempahan", pub_bm.data)

        # Guest can submit a booking request on single-unit homestay
        conn = get_connection(self.db_path)
        kampung_unit = conn.execute(
            """
            SELECT r.id FROM rooms r
            JOIN homestays h ON h.id = r.homestay_id
            WHERE h.slug = 'rumah-tamu-kampung'
            """
        ).fetchone()
        conn.close()

        ci = (date.today() + timedelta(days=25)).isoformat()
        co = (date.today() + timedelta(days=28)).isoformat()
        req = self.client.post(
            "/h/rumah-tamu-kampung/book",
            data={
                "room_id": str(kampung_unit["id"]),
                "guest_name": "Keluarga Aziz",
                "guest_phone": "0198881122",
                "check_in": ci,
                "check_out": co,
            },
            follow_redirects=False,
        )
        self.assertEqual(req.status_code, 302)
        self.assertIn("/status/", req.headers["Location"])

        # Second demo host login works and cannot delete its only unit
        login_resp = self._login("kampung@rumahtamu.my", "kampung123")
        self.assertEqual(login_resp.status_code, 302)
        cal = self.client.get("/calendar")
        self.assertEqual(cal.status_code, 200)
        self.assertIn(b"Rumah Tamu Kampung", cal.data)
        self.assertIn(b"Rumah Kampung (3 Bedrooms)", cal.data)

        del_last = self.client.post(
            f"/units/{kampung_unit['id']}/delete",
            follow_redirects=True,
        )
        self.assertEqual(del_last.status_code, 200)
        self.assertIn(b"keep at least 1 unit", del_last.data)

    def test_multi_unit_14_day_calendar_navigation_month_jump_and_mobile_cards(self) -> None:
        self._login()
        today = date.today()
        cal = self.client.get("/calendar")
        self.assertEqual(cal.status_code, 200)
        html = cal.data.decode("utf-8")

        # 14-day window controls, month picker, legend, and mobile day cards
        self.assertIn("Previous 2 weeks", html)
        self.assertIn("Next 2 weeks", html)
        self.assertIn("Today", html)
        self.assertIn('type="month" name="month"', html)
        self.assertIn('style="--day-count: 14;"', html)
        self.assertEqual(html.count('class="cal-day-head'), 14)
        self.assertEqual(html.count('class="mobile-day-card'), 14)
        self.assertIn("Deposit unpaid", html)
        self.assertIn("is-unpaid", html)
        self.assertIn("cal-mobile-days", html)
        self.assertIn("Free", html)

        # Next 2 weeks navigation shifts window start by +14 days
        next_start = (today + timedelta(days=14)).isoformat()
        next_resp = self.client.get(f"/calendar?start={next_start}")
        self.assertEqual(next_resp.status_code, 200)
        next_html = next_resp.data.decode("utf-8")
        self.assertIn(f'data-date="{next_start}"', next_html)
        self.assertIn(f'start={today.isoformat()}', next_html)

        # Month picker jump goes to 1st of that month
        jump_resp = self.client.get("/calendar?month=2027-02")
        self.assertEqual(jump_resp.status_code, 200)
        jump_html = jump_resp.data.decode("utf-8")
        self.assertIn("01 – 14 Feb 2027", jump_html)
        self.assertIn('data-date="2027-02-01"', jump_html)

    def test_single_unit_month_grid_calendar_and_navigation(self) -> None:
        self._login("kampung@rumahtamu.my", "kampung123")
        cal = self.client.get("/calendar")
        self.assertEqual(cal.status_code, 200)
        html = cal.data.decode("utf-8")

        # 7-column Mon..Sun month grid instead of 14-day timeline
        self.assertIn("host-month-grid", html)
        self.assertIn("host-month-weekdays", html)
        self.assertNotIn("Previous 2 weeks", html)
        self.assertNotIn("cal-mobile-days", html)
        for wk in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"):
            self.assertIn(f"<span>{wk}</span>", html)

        # Free days open Add Booking, stays show details colour-coded by source + unpaid marker
        self.assertIn('data-add-booking="true"', html)
        self.assertIn('data-booking-inspect="true"', html)
        self.assertIn("source-whatsapp", html)
        self.assertIn("Deposit unpaid", html)

        # Guest name appears on first day of stay (check seeded booking for Noraini Salleh)
        today = date.today()
        ci_noraini = today + timedelta(days=2)
        if ci_noraini.month == today.month:
            self.assertIn("Noraini Salleh", html)
        else:
            next_m = ci_noraini.strftime("%Y-%m")
            next_cal = self.client.get(f"/calendar?month={next_m}")
            self.assertIn(b"Noraini Salleh", next_cal.data)

        # Previous / Next month buttons work
        next_month_resp = self.client.get("/calendar?month=2027-03")
        self.assertEqual(next_month_resp.status_code, 200)
        self.assertIn(b"March 2027", next_month_resp.data)
        self.assertIn(b"month=2027-02", next_month_resp.data)
        self.assertIn(b"month=2027-04", next_month_resp.data)

    def test_active_upcoming_list_excludes_past_bookings(self) -> None:
        self._login()
        conn = get_connection(self.db_path)
        demo = conn.execute("SELECT id FROM homestays WHERE slug = 'demo-homestay'").fetchone()
        room = conn.execute(
            "SELECT id FROM rooms WHERE homestay_id = ? ORDER BY sort_order LIMIT 1",
            (demo["id"],),
        ).fetchone()

        today = date.today()
        past_ci = (today - timedelta(days=4)).isoformat()
        past_co = (today - timedelta(days=1)).isoformat()
        today_ci = (today - timedelta(days=2)).isoformat()
        today_co = today.isoformat()

        conn.execute(
            """
            INSERT INTO bookings (
                homestay_id, room_id, guest_name, guest_phone,
                check_in, check_out, source, status, deposit_status,
                private_token, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                demo["id"], room["id"], "Past Ended Guest", "+60190001234",
                past_ci, past_co, "Direct", "confirmed", "paid",
                "tok-past-ended", "", "2026-12-01 10:00:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO bookings (
                homestay_id, room_id, guest_name, guest_phone,
                check_in, check_out, source, status, deposit_status,
                private_token, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                demo["id"], room["id"], "Checkout Today Guest", "+60190001235",
                today_ci, today_co, "Direct", "confirmed", "paid",
                "tok-checkout-today", "", "2026-12-02 10:00:00",
            ),
        )
        conn.commit()
        conn.close()

        cal = self.client.get("/calendar")
        self.assertEqual(cal.status_code, 200)
        self.assertNotIn(b"Past Ended Guest", cal.data)
        self.assertIn(b"Checkout Today Guest", cal.data)

    def test_guest_page_deposit_info_hidden_dropdown_and_pageshow_reset(self) -> None:
        # EN public page shows deposit details + direct-to-host note, hides unit dropdown
        pub_en = self.client.get("/h/demo-homestay?lang=en")
        self.assertEqual(pub_en.status_code, 200)
        html_en = pub_en.data.decode("utf-8")
        self.assertIn("Deposit Details", html_en)
        self.assertIn("Deposit is paid directly to the host after the host confirms your booking.", html_en)
        self.assertIn("50% of total stay (min. RM 100)", html_en)
        self.assertIn("Maybank / DuitNow", html_en)
        self.assertIn("5101-2345-6789 (Demo Homestay Sabah)", html_en)
        self.assertNotIn('<select name="room_id"', html_en)
        self.assertIn('<input type="hidden" name="room_id" id="pubRoomSelect"', html_en)
        self.assertIn("pageshow", html_en)

        # BM public page shows translated deposit heading and note
        pub_bm = self.client.get("/h/demo-homestay?lang=bm")
        self.assertEqual(pub_bm.status_code, 200)
        html_bm = pub_bm.data.decode("utf-8")
        self.assertIn("Maklumat Deposit", html_bm)
        self.assertIn("Deposit dibayar terus kepada hos selepas hos mengesahkan tempahan anda.", html_bm)

        # public_guest.js re-enables submit button on pageshow (bfcache back navigation)
        with self.client.get("/static/public_guest.js") as js_resp:
            self.assertEqual(js_resp.status_code, 200)
            js_text = js_resp.data.decode("utf-8")
        self.assertIn("pageshow", js_text)
        self.assertIn("submitBtn.disabled = false", js_text)

        # When deposit fields are not set, show nothing
        conn = get_connection(self.db_path)
        conn.execute(
            """
            UPDATE homestays
            SET deposit_amount = '', deposit_bank = '', deposit_account = '',
                deposit_instructions = '', deposit_details = ''
            WHERE slug = 'demo-homestay'
            """
        )
        conn.commit()
        conn.close()

        pub_no_dep = self.client.get("/h/demo-homestay?lang=en")
        self.assertEqual(pub_no_dep.status_code, 200)
        html_no_dep = pub_no_dep.data.decode("utf-8")
        self.assertNotIn("deposit-info-box", html_no_dep)
        self.assertNotIn("Deposit is paid directly to the host", html_no_dep)


if __name__ == "__main__":
    unittest.main()
