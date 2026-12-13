import os
import sqlite3
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from pathlib import Path

from backend.app import focus_enforcer


class FakeProcess:
    def __init__(self, name, exe, deny_terminate=False):
        self.info = {"name": name, "exe": exe}
        self.deny_terminate = deny_terminate
        self.terminated = False
        self.killed = False

    def terminate(self):
        if self.deny_terminate:
            raise FakePsutil.AccessDenied()
        self.terminated = True

    def wait(self, timeout):
        return 0

    def kill(self):
        self.killed = True


class FakePsutil:
    class NoSuchProcess(Exception):
        pass

    class AccessDenied(Exception):
        pass

    class TimeoutExpired(Exception):
        pass

    def __init__(self, processes):
        self.processes = processes

    def process_iter(self, _attrs):
        return iter(self.processes)


class FakeOS:
    def __init__(self, name):
        self.name = name
        self.path = os.path


class FocusEnforcerTests(unittest.TestCase):
    def setUp(self):
        self.selected = [{"process_name": "target.exe", "exe_path": r"C:\Apps\target.exe"}]

    def test_terminates_only_the_exact_selected_executable_path(self):
        target = FakeProcess("target.exe", r"C:\Apps\target.exe")
        same_name_other_path = FakeProcess("target.exe", r"D:\Other\target.exe")
        psutil = FakePsutil([target, same_name_other_path])
        with patch.object(focus_enforcer, "os", FakeOS("nt")), patch.dict(sys.modules, {"psutil": psutil}):
            result = focus_enforcer.terminate_user_processes(self.selected)
        self.assertTrue(target.terminated)
        self.assertFalse(same_name_other_path.terminated)
        self.assertEqual(result["detected"], 1)
        self.assertEqual(result["closed"], 1)

    def test_access_denied_is_reported_and_not_claimed_as_closed(self):
        target = FakeProcess("target.exe", r"C:\Apps\target.exe", deny_terminate=True)
        psutil = FakePsutil([target])
        with patch.object(focus_enforcer, "os", FakeOS("nt")), patch.dict(sys.modules, {"psutil": psutil}):
            result = focus_enforcer.terminate_user_processes(self.selected)
        self.assertEqual(result["detected"], 1)
        self.assertEqual(result["closed"], 0)
        self.assertEqual(result["skipped"], ["target.exe"])

    def test_is_inert_off_windows(self):
        with patch.object(focus_enforcer, "os", FakeOS("posix")):
            result = focus_enforcer.terminate_user_processes(self.selected)
        self.assertFalse(result["supported"])
        self.assertEqual(result["closed"], 0)

    def test_psutil_is_declared_for_windows_installs(self):
        requirements = Path(__file__).resolve().parents[1] / "backend" / "requirements.txt"
        self.assertIn("psutil", requirements.read_text(encoding="utf-8").lower())

    def test_free_focus_session_runs_process_check_and_pause_stops_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / "focus.db"
            with sqlite3.connect(database) as db:
                db.executescript("""
                    CREATE TABLE tasks(id INTEGER PRIMARY KEY, due_date TEXT, start_time TEXT, end_time TEXT, status TEXT);
                    CREATE TABLE focus_sessions(id INTEGER PRIMARY KEY, task_id INTEGER, started_at TEXT,
                        ended_at TEXT, duration_seconds INTEGER DEFAULT 0, status TEXT,
                        note TEXT DEFAULT '', target_seconds INTEGER DEFAULT 0);
                    CREATE TABLE restricted_apps(id INTEGER PRIMARY KEY, process_name TEXT, exe_path TEXT, enabled INTEGER);
                """)
                db.execute("INSERT INTO focus_sessions(task_id,started_at,status,target_seconds) VALUES(NULL,?,'running',0)",
                           (datetime.now(timezone.utc).isoformat(),))
                db.execute("INSERT INTO restricted_apps(process_name,exe_path,enabled) VALUES(?,?,1)",
                           ("target.exe", self.selected[0]["exe_path"]))

            worker = focus_enforcer.FocusEnforcer(database)
            worker.enabled = True
            with patch.object(focus_enforcer, "os", FakeOS("nt")), patch.object(
                focus_enforcer, "terminate_user_processes", return_value={"detected": 1, "closed": 1, "skipped": []}
            ) as terminate:
                result = worker.tick()
                self.assertTrue(result["focus_session_active"])
                terminate.assert_called_once()
                with sqlite3.connect(database) as db:
                    db.execute("UPDATE focus_sessions SET status='paused'")
                result = worker.tick()
                self.assertFalse(result["focus_session_active"])
                self.assertEqual(terminate.call_count, 1)

    def test_scheduled_task_activates_limiting_but_event_alone_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / "schedule.db"
            with sqlite3.connect(database) as db:
                db.executescript("""
                    CREATE TABLE tasks(id INTEGER PRIMARY KEY, due_date TEXT, start_time TEXT, end_time TEXT, status TEXT);
                    CREATE TABLE focus_sessions(id INTEGER PRIMARY KEY, task_id INTEGER, started_at TEXT,
                        ended_at TEXT, duration_seconds INTEGER DEFAULT 0, status TEXT,
                        note TEXT DEFAULT '', target_seconds INTEGER DEFAULT 0);
                    CREATE TABLE restricted_apps(id INTEGER PRIMARY KEY, process_name TEXT, exe_path TEXT, enabled INTEGER);
                    CREATE TABLE important_dates(id INTEGER PRIMARY KEY, event_date TEXT, title TEXT);
                """)
                now = datetime(2026, 12, 13, 14, 30)
                db.execute("INSERT INTO tasks VALUES(1, ?, '14:00', '15:00', 'open')", (now.strftime('%Y-%m-%d'),))
                db.execute("INSERT INTO important_dates VALUES(1, ?, 'Event only')", (now.strftime('%Y-%m-%d'),))
                db.execute("INSERT INTO restricted_apps(process_name,exe_path,enabled) VALUES(?,?,1)",
                           ("target.exe", self.selected[0]["exe_path"]))

            worker = focus_enforcer.FocusEnforcer(database)
            worker.enabled = True
            with patch.object(focus_enforcer, "os", FakeOS("nt")), patch.object(
                focus_enforcer, "terminate_user_processes", return_value={"detected": 0, "closed": 0, "skipped": []}
            ) as terminate:
                result = worker.tick(now)
                self.assertEqual(result["active_task_ids"], [1])
                terminate.assert_called_once()

                with sqlite3.connect(database) as db:
                    db.execute("DELETE FROM tasks")
                worker.last_enforced = time.monotonic() - 1
                result = worker.tick(now)
                self.assertEqual(result["active_task_ids"], [])
                terminate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
