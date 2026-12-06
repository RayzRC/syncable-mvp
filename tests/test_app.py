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


if __name__ == "__main__":
    unittest.main()
