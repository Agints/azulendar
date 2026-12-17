"""Automated verification suite for Azulendar Lite (Apache 2.0)."""

from __future__ import annotations

import csv
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient

import db
import server


class AzulendarLiteTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._db_file = str(Path(self._tmpdir.name) / "test_azulendar.db")
        self._prev_db = os.environ.get("AZULENDAR_DB_PATH")
        os.environ["AZULENDAR_DB_PATH"] = self._db_file
        db.init_db(self._db_file)
        self.client = TestClient(server.app)

    def tearDown(self) -> None:
        if self._prev_db is None:
            os.environ.pop("AZULENDAR_DB_PATH", None)
        else:
            os.environ["AZULENDAR_DB_PATH"] = self._prev_db
        self._tmpdir.cleanup()

    def test_health_and_openapi(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["edition"], "lite")
        self.assertEqual(body["license"], "Apache-2.0")
        self.assertEqual(body["database"], "ok")

        docs = self.client.get("/docs")
        self.assertEqual(docs.status_code, 200)

        ui = self.client.get("/")
        self.assertEqual(ui.status_code, 200)
        self.assertIn("Metro Police Department", ui.text)

    def test_roster_list_create_and_update(self) -> None:
        res = self.client.get("/api/shifts")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["agency"], "Metro Police Department")
        self.assertGreaterEqual(data["count"], 12)

        filtered = self.client.get("/api/shifts", params={"watch": "1st Watch"})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(s["watch"] == "1st Watch" for s in filtered.json()["shifts"]))

        create_res = self.client.post(
            "/api/shifts",
            json={
                "officer_name": "Morgan Ellis",
                "badge_number": "MPD-2040",
                "rank": "Officer",
                "division": "Central Division",
                "watch": "2nd Watch",
                "shift_date": "2026-05-05",
                "start_time": "14:00",
                "end_time": "22:00",
                "beat": "Beat 120",
                "status": "Scheduled",
                "notes": "Community liaison patrol",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        shift_id = create_res.json()["shift"]["id"]

        patch_res = self.client.patch(
            f"/api/shifts/{shift_id}",
            json={"status": "On Duty", "beat": "Beat 121"},
        )
        self.assertEqual(patch_res.status_code, 200)
        updated = patch_res.json()["shift"]
        self.assertEqual(updated["status"], "On Duty")
        self.assertEqual(updated["beat"], "Beat 121")

    def test_shift_trade_lifecycle_approve_and_deny(self) -> None:
        shifts = self.client.get("/api/shifts").json()["shifts"]
        target_shift = shifts[0]

        # Submitting trade with same officer fails
        bad = self.client.post(
            "/api/trades",
            json={
                "shift_id": target_shift["id"],
                "requesting_officer": target_shift["officer_name"],
                "covering_officer": target_shift["officer_name"],
                "reason": "Self trade",
            },
        )
        self.assertEqual(bad.status_code, 400)

        # Create valid trade request
        created = self.client.post(
            "/api/trades",
            json={
                "shift_id": target_shift["id"],
                "requesting_officer": target_shift["officer_name"],
                "covering_officer": "Taylor Quinn",
                "reason": "Schedule swap",
            },
        )
        self.assertEqual(created.status_code, 201)
        trade_id = created.json()["trade"]["id"]
        self.assertEqual(created.json()["trade"]["status"], "Pending")

        # Supervisor approves trade -> shift updates automatically
        approved = self.client.patch(
            f"/api/trades/{trade_id}",
            json={"status": "Approved", "reviewed_by": "Sgt. Elena Morales"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["trade"]["status"], "Approved")

        refreshed = db.get_shift(target_shift["id"], db_path=self._db_file)
        self.assertIsNotNone(refreshed)
        self.assertEqual(refreshed["officer_name"], "Taylor Quinn")
        self.assertEqual(refreshed["status"], "Covered")

        # Supervisor can also deny a trade request
        second = self.client.post(
            "/api/trades",
            json={
                "shift_id": shifts[1]["id"],
                "requesting_officer": shifts[1]["officer_name"],
                "covering_officer": "Casey Lin",
                "reason": "Personal conflict",
            },
        )
        self.assertEqual(second.status_code, 201)
        second_id = second.json()["trade"]["id"]

        denied = self.client.patch(
            f"/api/trades/{second_id}",
            json={"status": "Denied", "reviewed_by": "Watch Commander"},
        )
        self.assertEqual(denied.status_code, 200)
        self.assertEqual(denied.json()["trade"]["status"], "Denied")

    def test_csv_export_and_formula_neutralization(self) -> None:
        # Insert a shift with a formula-like note to verify neutralization
        self.client.post(
            "/api/shifts",
            json={
                "officer_name": "Alex Rivera",
                "badge_number": "MPD-2099",
                "rank": "Officer",
                "division": "Harbor Division",
                "watch": "3rd Watch",
                "shift_date": "2026-05-05",
                "start_time": "22:00",
                "end_time": "06:00",
                "beat": "Beat 215",
                "status": "Scheduled",
                "notes": "=SUM(A1:A5)",
            },
        )

        res = self.client.get("/api/export/roster.csv")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.headers["content-type"])
        self.assertIn("azulendar-lite-roster.csv", res.headers["content-disposition"])

        rows = list(csv.DictReader(io.StringIO(res.text)))
        self.assertGreaterEqual(len(rows), 13)
        alex_row = next(r for r in rows if r["badge_number"] == "MPD-2099")
        self.assertEqual(alex_row["notes"], "'=SUM(A1:A5)")


if __name__ == "__main__":
    unittest.main()
