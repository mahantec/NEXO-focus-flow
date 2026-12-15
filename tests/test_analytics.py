import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from backend.app import main


class AnalyticsEndpointTests(unittest.TestCase):
    def test_analytics_returns_local_week_and_year_activity(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            database = data_dir / "focusflow.sqlite3"
            with patch.object(main, "DATA_DIR", data_dir), patch.object(main, "DB_PATH", database):
                main.migrate()
                started = datetime.now(timezone.utc) - timedelta(minutes=3)
                ended = datetime.now(timezone.utc)
                with main.connect() as db:
                    db.execute(
                        "INSERT INTO focus_sessions(started_at,ended_at,duration_seconds,status) VALUES(?,?,?,'done')",
                        (started.isoformat(), ended.isoformat(), 180),
                    )

                result = main.analytics()
                local_today = datetime.now().astimezone().date().isoformat()

                self.assertEqual(result["weekly_focus"].get(local_today), 180)
                self.assertEqual(result["daily_focus"].get(local_today), 180)
                self.assertEqual(result["week_focus_seconds"], 180)
                self.assertEqual(result["activity_year"], datetime.now().astimezone().year)


if __name__ == "__main__":
    unittest.main()
