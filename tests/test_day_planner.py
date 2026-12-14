import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from backend.app import main
from backend.app.day_planner import continue_day, reconcile, start_day


LOCAL = timezone(timedelta(hours=3, minutes=30))


class DayPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = self.root / "focusflow.sqlite3"
        self.data_patch = patch.object(main, "DATA_DIR", self.root)
        self.db_patch = patch.object(main, "DB_PATH", self.database)
        self.data_patch.start()
        self.db_patch.start()
        main.migrate()

    def tearDown(self):
        self.db_patch.stop()
        self.data_patch.stop()
        self.temp.cleanup()

    def add_task(self, title, start, end, day="2026-12-14", status="open"):
        with sqlite3.connect(self.database) as db:
            cursor = db.execute(
                "INSERT INTO tasks(title,due_date,start_time,end_time,status,created_at) VALUES(?,?,?,?,?,?)",
                (title, day, start, end, status, "2026-12-14T00:00:00+00:00"),
            )
            return cursor.lastrowid

    def at(self, hour, minute=0, second=0):
        return datetime(2026, 12, 14, hour, minute, second, tzinfo=LOCAL)

    def test_single_task_plan_runs_to_end_and_auto_completes(self):
        task_id = self.add_task("Mathematics", "07:00", "08:00")
        state = start_day(self.database, self.at(7))
        self.assertEqual(state["phase"], "focus")
        self.assertEqual(state["active_task"]["id"], task_id)
        self.assertEqual(state["remaining_seconds"], 3600)

        state = reconcile(self.database, now=self.at(8))
        self.assertEqual(state["phase"], "completed")
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["focus_seconds"], 3600)
        with sqlite3.connect(self.database) as db:
            self.assertEqual(db.execute("SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()[0], "done")
            self.assertEqual(db.execute("SELECT status,target_seconds FROM focus_sessions").fetchone(), ("done", 3600))

    def test_late_start_uses_remaining_window_and_notifies_time_is_running_out(self):
        self.add_task("Chemistry", "07:00", "08:00")
        state = start_day(self.database, self.at(7, 15))
        self.assertEqual(state["phase"], "focus")
        self.assertEqual(state["remaining_seconds"], 2700)
        self.assertTrue(any("Time is running out" in n["message"] for n in state["notices"]))

    def test_gap_is_unblocked_rest_until_continue_and_rest_is_counted(self):
        first = self.add_task("Mathematics", "07:00", "08:00")
        second = self.add_task("Programming", "08:35", "09:30")
        state = start_day(self.database, self.at(7))
        self.assertEqual(state["phase"], "focus")

        state = reconcile(self.database, now=self.at(8))
        self.assertEqual(state["phase"], "rest")
        self.assertEqual(state["remaining_seconds"], 35 * 60)
        self.assertEqual(state["rest_seconds"], 0)
        with sqlite3.connect(self.database) as db:
            self.assertEqual(db.execute("SELECT status FROM tasks WHERE id=?", (first,)).fetchone()[0], "done")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM focus_sessions WHERE status='running'").fetchone()[0], 0)

        state = reconcile(self.database, now=self.at(8, 35))
        self.assertEqual(state["phase"], "await_continue")
        self.assertTrue(any("Break time is over" in n["message"] for n in state["notices"]))
        state = continue_day(self.database, self.at(8, 35))
        self.assertEqual(state["phase"], "focus")
        self.assertEqual(state["active_task"]["id"], second)
        self.assertEqual(state["remaining_seconds"], 55 * 60)
        self.assertEqual(state["rest_seconds"], 35 * 60)

        state = reconcile(self.database, now=self.at(9, 30))
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["focus_seconds"], 60 * 60 + 55 * 60)
        with sqlite3.connect(self.database) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks WHERE status='done'").fetchone()[0], 2)

    def test_future_first_task_waits_then_focuses_at_local_schedule_boundary(self):
        task_id = self.add_task("Reading", "08:30", "09:30")
        state = start_day(self.database, self.at(8))
        self.assertEqual(state["phase"], "waiting")
        self.assertEqual(state["remaining_seconds"], 30 * 60)
        state = reconcile(self.database, now=self.at(8, 30))
        self.assertEqual(state["phase"], "focus")
        self.assertEqual(state["active_task"]["id"], task_id)

    def test_day_can_only_be_started_once_and_overlapping_items_are_rejected(self):
        self.add_task("One", "07:00", "08:00")
        self.add_task("Two", "07:30", "08:30")
        with self.assertRaisesRegex(ValueError, "cannot overlap"):
            start_day(self.database, self.at(7))
        with sqlite3.connect(self.database) as db:
            db.execute("DELETE FROM tasks")
        self.add_task("One", "07:00", "08:00")
        start_day(self.database, self.at(7))
        with self.assertRaisesRegex(ValueError, "already been started"):
            start_day(self.database, self.at(7, 1))


if __name__ == "__main__":
    unittest.main()
