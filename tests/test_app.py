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
            homestays = conn.execute("SELECT * FROM homestays").fetchall()
            rooms = conn.execute("SELECT * FROM rooms").fetchall()
            confirmed = conn.execute(
                "SELECT * FROM bookings WHERE status = 'confirmed'"
            ).fetchall()
            pending = conn.execute(
                "SELECT * FROM bookings WHERE status = 'pending'"
            ).fetchall()
            tokens = conn.execute(
                "SELECT DISTINCT private_token FROM bookings"
            ).fetchall()
        finally:
            conn.close()

        self.assertEqual(len(homestays), 1)
        self.assertEqual(homestays[0]["name"], "Demo Homestay")
        self.assertEqual(len(rooms), 3)
        self.assertEqual(len(confirmed), 6)
        self.assertEqual(len(pending), 1)
        self.assertEqual(len(tokens), 7)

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
        self.assertIn("1. Pilih Bilik".encode("utf-8"), bm_pub.data)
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


if __name__ == "__main__":
    unittest.main()
