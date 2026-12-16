import os
import tempfile
import unittest

from config import Config
from database import init_db


class PatientRegistrationWorkflowTests(unittest.TestCase):
    """End-to-end tests for Care Connect AI patient registration, login, and dashboard."""

    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        Config.DATABASE_PATH = self.db_path
        init_db()

        from app import app

        app.config["TESTING"] = True
        self.client = app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_dashboard_requires_login(self):
        resp = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.location)

    def test_register_login_duplicate_and_profile_update(self):
        # 1. Register new patient
        reg_resp = self.client.post(
            "/register",
            data={
                "first_name": "Aarav",
                "last_name": "Mehta",
                "date_of_birth": "1996-05-14",
                "gender": "Male",
                "phone": "+1 555 234 5678",
                "email": "aarav.mehta@example.com",
                "address": "120 Wellness Ave, Austin, TX",
                "blood_group": "O+",
                "emergency_contact_name": "Priya Mehta",
                "emergency_contact_phone": "+1 555 987 6543",
                "medical_history": "Mild asthma",
                "allergies": "Penicillin",
                "password": "SecurePassword123",
                "confirm_password": "SecurePassword123",
            },
            follow_redirects=True,
        )
        self.assertEqual(reg_resp.status_code, 200)
        body = reg_resp.get_data(as_text=True)
        self.assertIn("Patient ID:", body)
        self.assertIn("Aarav Mehta", body)
        self.assertIn("Mild asthma", body)
        self.assertIn("Penicillin", body)

        # 2. Logout and verify dashboard is protected
        self.client.get("/logout", follow_redirects=True)
        unauth_resp = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(unauth_resp.status_code, 302)

        # 3. Duplicate email registration should be blocked
        dup_resp = self.client.post(
            "/register",
            data={
                "first_name": "Aarav",
                "last_name": "Mehta",
                "date_of_birth": "1996-05-14",
                "gender": "Male",
                "phone": "+1 555 234 5678",
                "email": "aarav.mehta@example.com",
                "address": "120 Wellness Ave, Austin, TX",
                "blood_group": "O+",
                "emergency_contact_phone": "+1 555 987 6543",
                "password": "SecurePassword123",
                "confirm_password": "SecurePassword123",
            },
            follow_redirects=True,
        )
        self.assertIn("already exists", dup_resp.get_data(as_text=True))

        # 4. Login with valid credentials
        login_resp = self.client.post(
            "/login",
            data={"email": "aarav.mehta@example.com", "password": "SecurePassword123"},
            follow_redirects=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn("Welcome back, Aarav Mehta!", login_resp.get_data(as_text=True))

        # 5. Update profile
        upd_resp = self.client.post(
            "/profile/update",
            data={
                "first_name": "Aarav",
                "last_name": "Mehta",
                "phone": "+1 555 000 1111",
                "date_of_birth": "1996-05-14",
                "gender": "Male",
                "blood_group": "O+",
                "emergency_contact_name": "Priya Mehta",
                "emergency_contact_phone": "+1 555 987 6543",
                "address": "450 Care Blvd, Austin, TX",
                "medical_history": "Seasonal allergies",
                "allergies": "Penicillin, Dust",
            },
            follow_redirects=True,
        )
        self.assertEqual(upd_resp.status_code, 200)
        upd_body = upd_resp.get_data(as_text=True)
        self.assertIn("450 Care Blvd, Austin, TX", upd_body)
        self.assertIn("Penicillin, Dust", upd_body)


if __name__ == "__main__":
    unittest.main()
