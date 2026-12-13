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


if __name__ == "__main__":
    unittest.main()
