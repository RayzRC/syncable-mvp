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

        # Free dates create a pending Direct request
        free_ci = (date.today() + timedelta(days=20)).isoformat()
        free_co = (date.today() + timedelta(days=23)).isoformat()
        ok_resp = self.client.post(
            "/h/demo-homestay/book",
            data={
                "room_id": str(room_id),
                "guest_name": "Public Guest Ali",
                "guest_phone": "+60190009999",
                "check_in": free_ci,
                "check_out": free_co,
                "notes": "Arriving late",
            },
            follow_redirects=True,
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertIn(b"Your booking request is pending", ok_resp.data)
        # Guest phone must NOT be reflected on public confirmation page
        self.assertNotIn(b"+60190009999", ok_resp.data)

        conn = get_connection(self.db_path)
        saved = conn.execute(
            "SELECT * FROM bookings WHERE guest_name = 'Public Guest Ali'"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(saved)
        self.assertEqual(saved["status"], "pending")
        self.assertEqual(saved["source"], "Direct")
        self.assertEqual(saved["deposit_status"], "unpaid")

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


if __name__ == "__main__":
    unittest.main()
