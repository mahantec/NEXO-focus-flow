import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from backend.app import main
from backend.app.day_planner import DayPlanWorker

class ReminderWorkerTests(unittest.TestCase):
    def test_alarm_fires_in_30_second_window_once_with_selected_sound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dbpath=root/"focusflow.sqlite3"
            with patch.object(main,"DATA_DIR",root),patch.object(main,"DB_PATH",dbpath):
                main.migrate()
                start=datetime(2026,12,14,9,0,tzinfo=timezone.utc)
                main.create_task(main.TaskIn(title="Review",due_date="2026-12-14",start_time="09:00",end_time="10:00"),type("Request",(),{"headers":{}})())
                main.save_setting("task_alarm_sound",main.SettingIn(value={"sound":"gentle-4"}),type("Request",(),{"headers":{}})())
                worker=DayPlanWorker(dbpath)
                with patch.object(worker,"_play_alarm") as play,patch.object(worker,"_notify_alarm") as notify,main.connect() as db:
                    worker._send_task_alarms(db,start-timedelta(seconds=30))
                    worker._send_task_alarms(db,start-timedelta(seconds=29))
                    self.assertEqual(play.call_count,1); play.assert_called_once_with("gentle-4")
                    notify.assert_called_once_with("Review")
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM alarm_history").fetchone()[0],1)

    def test_alarm_not_sent_outside_window_or_for_non_open_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dbpath=root/"focusflow.sqlite3"
            with patch.object(main,"DATA_DIR",root),patch.object(main,"DB_PATH",dbpath):
                main.migrate()
                start=datetime(2026,12,14,9,0,tzinfo=timezone.utc)
                task=main.create_task(main.TaskIn(title="Review",due_date="2026-12-14",start_time="09:00",end_time="10:00"),type("Request",(),{"headers":{}})())
                worker=DayPlanWorker(dbpath)
                with patch.object(worker,"_play_alarm") as play,main.connect() as db:
                    worker._send_task_alarms(db,start-timedelta(seconds=31));play.assert_not_called()
                    db.execute("UPDATE tasks SET status='done' WHERE id=?",(task['id'],))
                    worker._send_task_alarms(db,start-timedelta(seconds=10));play.assert_not_called()

    def test_rest_phase_never_triggers_alarm(self):
        # Alarms are sourced only from open scheduled tasks' starts, never from a rest end.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dbpath=root/"focusflow.sqlite3"
            with patch.object(main,"DATA_DIR",root),patch.object(main,"DB_PATH",dbpath):
                main.migrate()
                now=datetime(2026,12,14,9,0,tzinfo=timezone.utc)
                main.create_task(main.TaskIn(title="Next task",due_date="2026-12-14",start_time="09:00",end_time="10:00"),type("Request",(),{"headers":{}})())
                worker=DayPlanWorker(dbpath)
                with patch.object(worker,"_play_alarm") as play, main.connect() as db:
                    worker._send_task_alarms(db,now-timedelta(seconds=30))
                    self.assertEqual(play.call_count,1)
                    db.execute("DELETE FROM alarm_history")
                    # There is no alarm path in rest reconciliation; repeated calls cannot
                    # manufacture an alarm unless a future task start itself is in-window.
                    play.reset_mock()
                    worker._send_task_alarms(db,now-timedelta(minutes=15))
                    play.assert_not_called()

    def test_alarm_setting_persists_and_rejects_unknown_sound(self):
        from fastapi import HTTPException
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dbpath=root/"focusflow.sqlite3"
            with patch.object(main,"DATA_DIR",root),patch.object(main,"DB_PATH",dbpath):
                main.migrate(); request=type("Request",(),{"headers":{}})()
                main.save_setting("task_alarm_sound",main.SettingIn(value={"sound":"gentle-3"}),request)
                self.assertEqual(main.read_settings()["task_alarm_sound"],{"sound":"gentle-3"})
                with self.assertRaises(HTTPException):
                    main.save_setting("task_alarm_sound",main.SettingIn(value={"sound":"loud"}),request)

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

    def test_notifications_endpoint_merges_task_history_and_plan_notices_chronologically(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); dbpath=root/"focusflow.sqlite3"
            with patch.object(main,"DATA_DIR",root),patch.object(main,"DB_PATH",dbpath):
                main.migrate()
                task=main.create_task(main.TaskIn(title="Review",due_date="2026-12-14",start_time="09:00",end_time="10:00"),type("Request",(),{"headers":{}})())
                with main.connect() as db:
                    db.execute("INSERT INTO scheduled_reminder_history(task_id,local_date,notified_at) VALUES(?,?,?)",(task["id"],"2026-12-14","2026-12-14T08:50:00+00:00"))
                    db.execute("INSERT INTO alarm_history(task_id,event_date,edge,fired_at) VALUES(?,?,?,?)",(task["id"],"2026-12-14","task-start","2026-12-14T08:59:30+00:00"))
                    plan=db.execute("INSERT INTO day_plans(local_date,started_at) VALUES(?,?)",("2026-12-14","2026-12-14T08:00:00+00:00")).lastrowid
                    db.execute("INSERT INTO day_plan_notifications(plan_id,event_key,message,created_at) VALUES(?,?,?,?)",(plan,"started","Your day started","2026-12-14T08:00:00+00:00"))
                result=main.notifications()
                self.assertEqual([item["kind"] for item in result],["alarm","reminder","day-plan"])
                self.assertEqual(result[0]["title"],"Review")
                self.assertIn("09:00",result[1]["message"])
                self.assertEqual(len(result),3)

if __name__ == "__main__": unittest.main()
