import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import main


class DummyRequest:
    headers = {}


class TaskFocusDurationTests(unittest.TestCase):
    def with_database(self, callback):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            database = data_dir / "focusflow.sqlite3"
            with patch.object(main, "DATA_DIR", data_dir), patch.object(main, "DB_PATH", database):
                main.migrate()
                return callback()

    def test_scheduled_task_needs_no_estimate(self):
        def create():
            task = main.TaskIn(
                title="One hour task",
                due_date="2026-12-14",
                start_time="09:00",
                end_time="10:00",
            )
            return main.create_task(task, DummyRequest())

        saved = self.with_database(create)
        self.assertEqual(saved["start_time"], "09:00")
        self.assertEqual(saved["end_time"], "10:00")
        self.assertIsNone(saved["estimated_minutes"])

    def test_unscheduled_task_requires_an_estimate(self):
        task = main.TaskIn(title="Unscheduled task")
        with self.assertRaises(HTTPException) as error:
            main.create_task(task, DummyRequest())
        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("estimate", error.exception.detail.lower())

    def test_unscheduled_task_saves_its_estimate(self):
        def create():
            task = main.TaskIn(title="Two hour task", estimated_minutes=120)
            return main.create_task(task, DummyRequest())

        saved = self.with_database(create)
        self.assertEqual(saved["estimated_minutes"], 120)

    def test_scheduled_task_cannot_be_manually_completed(self):
        def check():
            task = main.create_task(main.TaskIn(title="Scheduled", due_date="2026-12-14", start_time="09:00", end_time="10:00"), DummyRequest())
            with self.assertRaises(HTTPException) as error:
                main.update_task(task["id"], {"status":"done"}, DummyRequest())
            self.assertEqual(error.exception.status_code, 409)
        self.with_database(check)

    def test_free_task_can_be_manually_completed_during_day_plan(self):
        def check():
            task = main.create_task(main.TaskIn(title="Free item", due_date="2026-12-14", estimated_minutes=20), DummyRequest())
            with main.connect() as db:
                db.execute("INSERT INTO day_plans(local_date,status,phase,started_at) VALUES('2026-12-14','running','focus','2026-12-14T08:00:00+00:00')")
            updated = main.update_task(task["id"], {"status":"done"}, DummyRequest())
            self.assertEqual(updated["status"], "done")
        self.with_database(check)


if __name__ == "__main__":
    unittest.main()
