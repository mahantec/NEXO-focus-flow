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


if __name__ == "__main__":
    unittest.main()
