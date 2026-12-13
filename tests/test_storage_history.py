import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from backend.app import main


class DummyRequest:
    headers = {}


class StorageAndHistoryTests(unittest.TestCase):
    def test_windows_default_storage_is_under_local_app_data(self):
        fake_os = SimpleNamespace(
            name="nt",
            environ={"LOCALAPPDATA": "/mock/current-user/AppData/Local", "FOCUS_FLOW_DATA": ""},
        )
        with patch.object(main, "os", fake_os):
            self.assertEqual(
                main.default_data_directory(),
                Path("/mock/current-user/AppData/Local") / "NEXODEV" / "FOCUS FLOW",
            )

    def test_legacy_database_is_copied_without_deleting_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "program"
            legacy = root / "data" / "focusflow.sqlite3"
            legacy.parent.mkdir(parents=True)
            with sqlite3.connect(legacy) as db:
                db.execute("CREATE TABLE saved(value TEXT)")
                db.execute("INSERT INTO saved VALUES('keep me')")

            data_dir = Path(tmp) / "user-profile" / "NEXODEV" / "FOCUS FLOW"
            destination = data_dir / "focusflow.sqlite3"
            with patch.object(main, "ROOT", root), patch.object(main, "DATA_DIR", data_dir), patch.object(
                main, "DB_PATH", destination
            ), patch.dict(os.environ, {"FOCUS_FLOW_DATA": ""}):
                self.assertTrue(main.migrate_legacy_database())
                self.assertTrue(legacy.exists())
                with sqlite3.connect(destination) as db:
                    self.assertEqual(db.execute("SELECT value FROM saved").fetchone()[0], "keep me")
                self.assertFalse(main.migrate_legacy_database())

    def test_history_delete_removes_only_completed_focus_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "user-data"
            database = data_dir / "focusflow.sqlite3"
            with patch.object(main, "DATA_DIR", data_dir), patch.object(main, "DB_PATH", database):
                main.migrate()
                with main.connect() as db:
                    db.execute("INSERT INTO tasks(title,created_at) VALUES('Keep task','2026-01-01T00:00:00+00:00')")
                    for status in ("done", "running", "paused"):
                        db.execute(
                            "INSERT INTO focus_sessions(started_at,status) VALUES(?,?)",
                            ("2026-01-01T00:00:00+00:00", status),
                        )
                    db.execute("INSERT INTO important_dates(title,event_date) VALUES('Keep date','2026-01-02')")

                result = main.delete_focus_history(DummyRequest())

                self.assertEqual(result["deleted"], 1)
                self.assertTrue(result["active_sessions_preserved"])
                with main.connect() as db:
                    self.assertEqual([r[0] for r in db.execute("SELECT status FROM focus_sessions ORDER BY id")], ["running", "paused"])
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 1)
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM important_dates").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
