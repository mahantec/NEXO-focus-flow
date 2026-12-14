import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from backend.app import main
from backend.app.day_planner import DayPlanWorker

class ReminderWorkerTests(unittest.TestCase):
    def test_reminder_sent_once_with_saved_lead_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dbpath=root/"focusflow.sqlite3"
            with patch.object(main,"DATA_DIR",root),patch.object(main,"DB_PATH",dbpath):
                main.migrate()
                now=datetime(2026,12,14,8,50,tzinfo=timezone.utc)
                main.create_task(main.TaskIn(title="Review",due_date="2026-12-14",start_time="09:00",end_time="10:00"),type("Request",(),{"headers":{}})())
                main.save_setting("notification_lead_minutes",main.SettingIn(value={"minutes":10}),type("Request",(),{"headers":{}})())
                worker=DayPlanWorker(dbpath)
                with patch.object(worker,"_notify_windows") as notify, main.connect() as db:
                    worker._send_task_reminders(db,now)
                    worker._send_task_reminders(db,now)
                    self.assertEqual(notify.call_count,1)
                    self.assertIn("Review",notify.call_args.args[0])

if __name__ == "__main__": unittest.main()
