import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from backend.app import main


class DummyRequest:
    headers = {}


class EnforcementDefaultsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.data_patch = patch.object(main, "DATA_DIR", root)
        self.db_patch = patch.object(main, "DB_PATH", root / "focusflow.sqlite3")
        self.os_patch = patch.object(main, "os", SimpleNamespace(name="nt"))
        self.data_patch.start()
        self.db_patch.start()
        self.os_patch.start()
        self.previous_enabled = main.enforcer.enabled
        main.enforcer.enabled = False
        main.migrate()

    def tearDown(self):
        main.enforcer.enabled = self.previous_enabled
        self.os_patch.stop()
        self.db_patch.stop()
        self.data_patch.stop()
        self.temp.cleanup()

    def test_first_selected_windows_app_is_added_and_arms_default(self):
        executable = Path(self.temp.name) / "selected.exe"
        executable.write_bytes(b"test placeholder")

        saved = main.add_blocked({"exe_path": str(executable)}, DummyRequest())

        self.assertEqual(saved["display_name"], "selected")
        self.assertTrue(main.enforcer.enabled)
        with main.connect() as db:
            self.assertEqual(db.execute("SELECT value FROM settings WHERE key='enforcement_enabled'").fetchone()[0], "true")

    def test_existing_selected_apps_auto_arm_when_setting_was_never_saved(self):
        with main.connect() as db:
            db.execute("INSERT INTO restricted_apps(display_name,process_name,exe_path,enabled) VALUES('Selected','selected.exe','C:/selected.exe',1)")

        self.assertTrue(main.configure_enforcement_default())
        with main.connect() as db:
            self.assertEqual(db.execute("SELECT value FROM settings WHERE key='enforcement_enabled'").fetchone()[0], "true")

    def test_explicit_emergency_unlock_stays_off_at_startup(self):
        with main.connect() as db:
            db.execute("INSERT INTO restricted_apps(display_name,process_name,exe_path,enabled) VALUES('Selected','selected.exe','C:/selected.exe',1)")
            db.execute("INSERT INTO settings(key,value) VALUES('enforcement_enabled','false')")

        self.assertFalse(main.configure_enforcement_default())
        with main.connect() as db:
            self.assertEqual(db.execute("SELECT value FROM settings WHERE key='enforcement_enabled'").fetchone()[0], "false")


    def test_notification_delete_removes_only_exact_kind_and_id(self):
        with main.connect() as db:
            task = db.execute("INSERT INTO tasks(title,created_at) VALUES('keep','now')").lastrowid
            plan = db.execute("INSERT INTO day_plans(local_date,started_at) VALUES('2026-01-01','now')").lastrowid
            day_id = db.execute("INSERT INTO day_plan_notifications(plan_id,event_key,message,created_at) VALUES(?,?,?,?)", (plan, "a", "one", "now")).lastrowid
            reminder_id = db.execute("INSERT INTO scheduled_reminder_history(task_id,local_date,notified_at) VALUES(?,?,?)", (task, "2026-01-01", "now")).lastrowid
            alarm_id = db.execute("INSERT INTO alarm_history(task_id,event_date,edge,fired_at) VALUES(?,?,?,?)", (task, "2026-01-01", "start", "now")).lastrowid
        self.assertEqual(main.delete_notification("reminder", reminder_id, DummyRequest()), {"ok": True})
        with main.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM day_plan_notifications WHERE id=?", (day_id,)).fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM alarm_history WHERE rowid=?", (alarm_id,)).fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM scheduled_reminder_history WHERE rowid=?", (reminder_id,)).fetchone()[0], 0)
        foreign = type("Foreign", (), {"headers": {"origin": "https://example.com"}})()
        with self.assertRaises(Exception) as denied:
            main.delete_notification("alarm", alarm_id, foreign)
        self.assertEqual(denied.exception.status_code, 403)
        with self.assertRaises(Exception) as missing:
            main.delete_notification("alarm", 99999, DummyRequest())
        self.assertEqual(missing.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
