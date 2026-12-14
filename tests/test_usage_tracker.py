import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from backend.app.usage_tracker import UsageTracker, usage_summary


class UsageTrackerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "usage.db"
        with sqlite3.connect(self.database) as db:
            db.execute("""CREATE TABLE app_usage_daily(
                local_date TEXT NOT NULL, app_key TEXT NOT NULL, app_name TEXT NOT NULL,
                duration_seconds INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(local_date,app_key))""")

    def tearDown(self):
        self.temp.cleanup()

    def test_app_switches_are_attributed_to_previous_foreground_app(self):
        current = {"app_key": "alpha.exe", "app_name": "Alpha"}
        tracker = UsageTracker(self.database, provider=lambda: current, supported=True, max_gap=5)
        tracker.sample(0, datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc))
        current = {"app_key": "beta.exe", "app_name": "Beta"}
        tracker.sample(1, datetime(2026, 12, 14, 9, 0, 1, tzinfo=timezone.utc))
        current = None
        tracker.sample(2, datetime(2026, 12, 14, 9, 0, 2, tzinfo=timezone.utc))

        summary = usage_summary(self.database, "2026-12-14", True)
        self.assertEqual(summary["total_seconds"], 2)
        self.assertEqual({a["app_key"]: a["duration_seconds"] for a in summary["apps"]}, {"alpha.exe": 1, "beta.exe": 1})
        self.assertEqual(sum(a["percentage"] for a in summary["apps"]), 100)

    def test_long_sampling_gap_is_not_backfilled_after_suspend(self):
        app = {"app_key": "alpha.exe", "app_name": "Alpha"}
        tracker = UsageTracker(self.database, provider=lambda: app, supported=True, max_gap=4)
        tracker.sample(0, datetime(2026, 12, 14, 23, 59, 58, tzinfo=timezone.utc))
        tracker.sample(100, datetime(2026, 12, 15, 0, 1, 38, tzinfo=timezone.utc))
        tracker.sample(101, datetime(2026, 12, 15, 0, 1, 39, tzinfo=timezone.utc))
        self.assertEqual(usage_summary(self.database, "2026-12-14", True)["total_seconds"], 0)
        self.assertEqual(usage_summary(self.database, "2026-12-15", True)["total_seconds"], 1)

    def test_interval_crossing_midnight_uses_previous_sample_local_date(self):
        app = {"app_key": "alpha.exe", "app_name": "Alpha"}
        tracker = UsageTracker(self.database, provider=lambda: app, supported=True, max_gap=4)
        tracker.sample(0, datetime(2026, 12, 14, 23, 59, 59, tzinfo=timezone.utc))
        tracker.sample(1, datetime(2026, 12, 15, 0, 0, 0, tzinfo=timezone.utc))
        tracker.sample(2, datetime(2026, 12, 15, 0, 0, 1, tzinfo=timezone.utc))
        self.assertEqual(usage_summary(self.database, "2026-12-14", True)["total_seconds"], 1)
        self.assertEqual(usage_summary(self.database, "2026-12-15", True)["total_seconds"], 1)

    def test_unsupported_platform_reports_no_usage(self):
        summary = usage_summary(self.database, "2026-12-14", False)
        self.assertFalse(summary["supported"])
        self.assertEqual(summary["apps"], [])


if __name__ == "__main__":
    unittest.main()
