"""Persistent local-clock day-plan runner for scheduled task Focus and rest phases."""
from __future__ import annotations

import sqlite3
import threading
import time
from datetime import date, datetime, time as wall_time, timezone
from pathlib import Path


def local_now() -> datetime:
    return datetime.now().astimezone()


def _connect(path: str | Path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def _aware_now(now: datetime | None) -> datetime:
    value = now or local_now()
    return value.astimezone() if value.tzinfo is None else value


def _window(local_date: str, value: str, tzinfo) -> datetime:
    day = date.fromisoformat(local_date)
    hour, minute = map(int, value.split(":", 1))
    return datetime.combine(day, wall_time(hour, minute), tzinfo=tzinfo)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat(timespec="seconds") if value else None


def _parse(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _tasks(db, local_date: str):
    return db.execute(
        "SELECT * FROM tasks WHERE due_date=? AND start_time IS NOT NULL AND end_time IS NOT NULL ORDER BY start_time,id",
        (local_date,),
    ).fetchall()


def _open_tasks(db, local_date: str):
    return [task for task in _tasks(db, local_date) if task["status"] == "open"]


def _notice(db, plan_id: int, key: str, message: str, now: datetime):
    db.execute(
        "INSERT OR IGNORE INTO day_plan_notifications(plan_id,event_key,message,created_at) VALUES(?,?,?,?)",
        (plan_id, key, message, _iso(now)),
    )


def _next_open(db, local_date: str, after: datetime | None, tzinfo):
    for task in _open_tasks(db, local_date):
        start = _window(local_date, task["start_time"], tzinfo)
        if after is None or start >= after:
            return task
    return None


def _begin_focus(db, plan, task, now: datetime, late: bool = False):
    end = _window(plan["local_date"], task["end_time"], now.tzinfo)
    remaining = max(1, int((end - now).total_seconds()))
    started_utc = now.astimezone(timezone.utc).isoformat(timespec="seconds")
    cur = db.execute(
        "INSERT INTO focus_sessions(task_id,started_at,status,target_seconds,note) VALUES(?,?,'running',?,'Daily plan')",
        (task["id"], started_utc, remaining),
    )
    db.execute(
        "UPDATE day_plans SET phase='focus',current_task_id=?,current_session_id=?,next_task_id=NULL,phase_started_at=?,phase_ends_at=?,rest_started_at=NULL WHERE id=?",
        (task["id"], cur.lastrowid, _iso(now), _iso(end), plan["id"]),
    )
    if late:
        _notice(db, plan["id"], f"late-start:{task['id']}", f"Time is running out — start {task['title']} now.", now)


def _finish_focus(db, plan, task, task_end: datetime, now: datetime):
    session_id = plan["current_session_id"]
    if session_id:
        row = db.execute("SELECT * FROM focus_sessions WHERE id=?", (session_id,)).fetchone()
        if row and row["status"] == "running":
            started = datetime.fromisoformat(row["started_at"])
            elapsed = max(0, int((task_end.astimezone(timezone.utc) - started.astimezone(timezone.utc)).total_seconds()))
            duration = int(row["duration_seconds"] or 0) + elapsed
            db.execute(
                "UPDATE focus_sessions SET status='done',ended_at=?,duration_seconds=? WHERE id=? AND status='running'",
                (task_end.astimezone(timezone.utc).isoformat(timespec="seconds"), duration, session_id),
            )
    db.execute(
        "UPDATE tasks SET status='done',completed_at=? WHERE id=? AND status='open'",
        (task_end.astimezone(timezone.utc).isoformat(timespec="seconds"), task["id"]),
    )
    db.execute(
        "UPDATE day_plans SET current_task_id=NULL,current_session_id=NULL,phase_started_at=?,phase_ends_at=NULL WHERE id=?",
        (_iso(task_end), plan["id"]),
    )


def _finish_rest_seconds(db, plan, now: datetime):
    rest_started = _parse(plan["rest_started_at"])
    if rest_started:
        total = max(0, int((now - rest_started).total_seconds()))
        db.execute("UPDATE day_plans SET rest_seconds=rest_seconds+?,rest_started_at=NULL WHERE id=?", (total, plan["id"]))


def _complete_day(db, plan, when: datetime):
    _finish_rest_seconds(db, plan, when)
    db.execute(
        "UPDATE day_plans SET status='completed',phase='completed',current_task_id=NULL,current_session_id=NULL,next_task_id=NULL,phase_ends_at=NULL,completed_at=? WHERE id=?",
        (_iso(when), plan["id"]),
    )


def _set_rest_or_next(db, plan, finished_task, task_end: datetime, now: datetime):
    candidate = _next_open(db, plan["local_date"], task_end, now.tzinfo)
    if candidate is None:
        _complete_day(db, plan, task_end)
        return
    next_start = _window(plan["local_date"], candidate["start_time"], now.tzinfo)
    next_end = _window(plan["local_date"], candidate["end_time"], now.tzinfo)
    gap = max(0, int((next_start - task_end).total_seconds()))
    if gap == 0:
        if now < next_end:
            _begin_focus(db, plan, candidate, now, late=now > next_start)
        else:
            # A zero-gap task whose entire window elapsed while the app was asleep is
            # completed by reconciliation, then the subsequent gap is handled normally.
            db.execute("UPDATE tasks SET status='done',completed_at=? WHERE id=? AND status='open'", (_iso(next_end), candidate["id"]))
            _notice(db, plan["id"], f"elapsed:{candidate['id']}", f"The scheduled time for {candidate['title']} has ended.", now)
            plan = db.execute("SELECT * FROM day_plans WHERE id=?", (plan["id"],)).fetchone()
            _set_rest_or_next(db, plan, candidate, next_end, now)
        return
    phase = "rest" if now < next_start else "await_continue"
    db.execute(
        "UPDATE day_plans SET phase=?,status='running',current_task_id=NULL,current_session_id=NULL,next_task_id=?,phase_started_at=?,phase_ends_at=?,rest_started_at=? WHERE id=?",
        (phase, candidate["id"], _iso(task_end), _iso(next_start), _iso(task_end), plan["id"]),
    )
    if phase == "await_continue":
        _notice(db, plan["id"], f"rest-ended:{candidate['id']}", "Break time is over. Continue your day when you are ready.", now)


def _skip_elapsed_next(db, plan, now: datetime):
    """Close an unstarted task whose scheduled window elapsed while Continue was pending."""
    task = db.execute("SELECT * FROM tasks WHERE id=?", (plan["next_task_id"],)).fetchone() if plan["next_task_id"] else None
    if not task or task["status"] != "open":
        task = _next_open(db, plan["local_date"], _parse(plan["phase_started_at"]), now.tzinfo)
    if not task:
        _complete_day(db, plan, now)
        return
    end = _window(plan["local_date"], task["end_time"], now.tzinfo)
    if now < end:
        return
    db.execute("UPDATE tasks SET status='done',completed_at=? WHERE id=? AND status='open'", (_iso(end), task["id"]))
    _notice(db, plan["id"], f"elapsed:{task['id']}", f"The scheduled time for {task['title']} has ended.", now)
    plan = db.execute("SELECT * FROM day_plans WHERE id=?", (plan["id"],)).fetchone()
    _finish_rest_seconds(db, plan, min(now, end))
    _set_rest_or_next(db, plan, task, end, now)


def _reconcile(db, plan, now: datetime):
    if not plan or plan["status"] != "running":
        return
    phase = plan["phase"]
    if phase == "focus":
        task = db.execute("SELECT * FROM tasks WHERE id=?", (plan["current_task_id"],)).fetchone() if plan["current_task_id"] else None
        end = _parse(plan["phase_ends_at"])
        if not task or not end:
            _complete_day(db, plan, now)
        elif now >= end:
            _finish_focus(db, plan, task, end, now)
            plan = db.execute("SELECT * FROM day_plans WHERE id=?", (plan["id"],)).fetchone()
            _set_rest_or_next(db, plan, task, end, now)
    elif phase == "rest":
        end = _parse(plan["phase_ends_at"])
        if end and now >= end:
            db.execute("UPDATE day_plans SET phase='await_continue' WHERE id=?", (plan["id"],))
            task = db.execute("SELECT title FROM tasks WHERE id=?", (plan["next_task_id"],)).fetchone() if plan["next_task_id"] else None
            title = task["title"] if task else "your next task"
            _notice(db, plan["id"], f"rest-ended:{plan['next_task_id']}", f"Break time is over. Continue your day with {title}.", now)
    elif phase == "waiting":
        start = _parse(plan["phase_ends_at"])
        if start and now >= start:
            task = db.execute("SELECT * FROM tasks WHERE id=?", (plan["next_task_id"],)).fetchone() if plan["next_task_id"] else None
            if task and task["status"] == "open":
                task_end = _window(plan["local_date"], task["end_time"], now.tzinfo)
                if now < task_end:
                    _begin_focus(db, plan, task, now, late=now > start)
                else:
                    _skip_elapsed_next(db, plan, now)
            else:
                _complete_day(db, plan, now)
    elif phase == "await_continue":
        _skip_elapsed_next(db, plan, now)


def reconcile(database_path: str | Path, local_date: str | None = None, now: datetime | None = None):
    clock = _aware_now(now)
    key = local_date or clock.date().isoformat()
    with _connect(database_path) as db:
        db.execute("BEGIN IMMEDIATE")
        plan = db.execute("SELECT * FROM day_plans WHERE local_date=?", (key,)).fetchone()
        _reconcile(db, plan, clock)
        return _state(db, key, clock)


def start_day(database_path: str | Path, now: datetime | None = None):
    clock = _aware_now(now)
    key = clock.date().isoformat()
    with _connect(database_path) as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM day_plans WHERE local_date=?", (key,)).fetchone():
            raise ValueError("Your day has already been started. Continue the existing day plan.")
        if db.execute("SELECT 1 FROM focus_sessions WHERE status IN ('running','paused') LIMIT 1").fetchone():
            raise ValueError("Finish the current Focus session before starting your day.")
        tasks = [t for t in _tasks(db, key) if t["status"] == "open"]
        if not tasks:
            raise ValueError("Add at least one scheduled task for today before starting your day.")
        previous_end = None
        for task in tasks:
            start = _window(key, task["start_time"], clock.tzinfo)
            end = _window(key, task["end_time"], clock.tzinfo)
            if end <= start:
                raise ValueError(f"Choose a valid time range for {task['title']}.")
            if previous_end and start < previous_end:
                raise ValueError("Daily plan tasks cannot overlap. Adjust their start and end times.")
            previous_end = end
        live_or_future = [t for t in tasks if _window(key, t["end_time"], clock.tzinfo) > clock]
        if not live_or_future:
            raise ValueError("All scheduled tasks for today have already ended.")
        cur = db.execute(
            "INSERT INTO day_plans(local_date,status,phase,started_at,phase_started_at) VALUES(?,'running','waiting',?,?)",
            (key, _iso(clock), _iso(clock)),
        )
        plan = db.execute("SELECT * FROM day_plans WHERE id=?", (cur.lastrowid,)).fetchone()
        active = next((t for t in live_or_future if _window(key, t["start_time"], clock.tzinfo) <= clock < _window(key, t["end_time"], clock.tzinfo)), None)
        if active:
            _begin_focus(db, plan, active, clock, late=clock > _window(key, active["start_time"], clock.tzinfo))
        else:
            upcoming = next((t for t in live_or_future if _window(key, t["start_time"], clock.tzinfo) > clock), live_or_future[0])
            next_start = _window(key, upcoming["start_time"], clock.tzinfo)
            prior = any(_window(key, t["end_time"], clock.tzinfo) <= clock for t in tasks)
            phase = "rest" if prior else "waiting"
            db.execute(
                "UPDATE day_plans SET phase=?,next_task_id=?,phase_started_at=?,phase_ends_at=?,rest_started_at=? WHERE id=?",
                (phase, upcoming["id"], _iso(clock), _iso(next_start), _iso(clock) if phase == "rest" else None, plan["id"]),
            )
            if clock > _window(key, upcoming["start_time"], clock.tzinfo):
                _notice(db, plan["id"], f"late-start:{upcoming['id']}", f"Time is running out — {upcoming['title']} is next.", clock)
        return _state(db, key, clock)


def continue_day(database_path: str | Path, now: datetime | None = None):
    clock = _aware_now(now)
    key = clock.date().isoformat()
    with _connect(database_path) as db:
        db.execute("BEGIN IMMEDIATE")
        plan = db.execute("SELECT * FROM day_plans WHERE local_date=?", (key,)).fetchone()
        if not plan or plan["status"] != "running" or plan["phase"] != "await_continue":
            raise ValueError("Your break is not finished yet.")
        end = _parse(plan["phase_ends_at"])
        if end and clock < end:
            raise ValueError("The break timer is still running.")
        _skip_elapsed_next(db, plan, clock)
        plan = db.execute("SELECT * FROM day_plans WHERE local_date=?", (key,)).fetchone()
        if plan and plan["status"] == "running" and plan["phase"] == "await_continue":
            task = db.execute("SELECT * FROM tasks WHERE id=?", (plan["next_task_id"],)).fetchone()
            if not task or task["status"] != "open":
                _complete_day(db, plan, clock)
            else:
                _finish_rest_seconds(db, plan, clock)
                start = _window(key, task["start_time"], clock.tzinfo)
                _begin_focus(db, db.execute("SELECT * FROM day_plans WHERE id=?", (plan["id"],)).fetchone(), task, clock, late=clock > start)
        return _state(db, key, clock)


def _state(db, local_date: str, now: datetime):
    plan = db.execute("SELECT * FROM day_plans WHERE local_date=?", (local_date,)).fetchone()
    tasks = [dict(t) for t in _tasks(db, local_date)]
    if not plan:
        phase, status = "not_started", "not_started"
        active = next_task = None
        remaining = 0
        rest_seconds = 0
        plan_dict = None
    else:
        plan_dict = dict(plan)
        phase, status = plan["phase"], plan["status"]
        active = next((t for t in tasks if t["id"] == plan["current_task_id"]), None)
        next_task = next((t for t in tasks if t["id"] == plan["next_task_id"]), None)
        end = _parse(plan["phase_ends_at"])
        remaining = max(0, int((end - now).total_seconds())) if end else 0
        rest_seconds = int(plan["rest_seconds"] or 0)
        rest_started = _parse(plan["rest_started_at"])
        if rest_started and phase in ("rest", "await_continue"):
            rest_seconds += max(0, int((now - rest_started).total_seconds()))
    focus_seconds = 0
    for row in db.execute("SELECT started_at,duration_seconds,status FROM focus_sessions"):
        if not row["started_at"]:
            continue
        try:
            started = datetime.fromisoformat(row["started_at"])
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            if started.astimezone(now.tzinfo).date().isoformat() != local_date:
                continue
            seconds = int(row["duration_seconds"] or 0)
            if row["status"] == "running":
                seconds += max(0, int((now.astimezone(timezone.utc) - started.astimezone(timezone.utc)).total_seconds()))
            focus_seconds += seconds
        except (TypeError, ValueError):
            continue
    notices = []
    if plan:
        notices = [dict(r) for r in db.execute("SELECT id,event_key,message,created_at FROM day_plan_notifications WHERE plan_id=? ORDER BY id DESC LIMIT 10", (plan["id"],))]
        notices.reverse()
    return {
        "local_date": local_date,
        "local_time": now.isoformat(timespec="seconds"),
        "timezone": str(now.tzinfo),
        "status": status,
        "phase": phase,
        "plan": plan_dict,
        "tasks": tasks,
        "active_task": active,
        "next_task": next_task,
        "remaining_seconds": remaining,
        "focus_seconds": focus_seconds,
        "rest_seconds": rest_seconds,
        "notices": notices,
    }


class DayPlanWorker:
    """Reconcile an active day plan even when the browser view is elsewhere or closed."""

    def __init__(self, database_path: str | Path, interval: float = 0.75):
        self.database_path = str(database_path)
        self.interval = interval
        self._stop = threading.Event()
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self._stop.clear()
        self.thread = threading.Thread(target=self._loop, name="FocusFlowDayPlan", daemon=True)
        self.thread.start()

    def stop(self):
        self._stop.set()
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=2)
        self.thread = None

    def _send_task_alarms(self, db, now):
        if now.tzinfo is None:
            now = now.astimezone()
        local_date = now.date().isoformat()
        setting = db.execute("SELECT value FROM settings WHERE key='task_alarm_sound'").fetchone()
        try:
            sound = __import__('json').loads(setting[0]).get('sound', 'gentle-1') if setting else 'gentle-1'
        except (TypeError, ValueError, AttributeError):
            sound = 'gentle-1'
        if sound not in {f'gentle-{i}' for i in range(1, 6)}:
            sound = 'gentle-1'
        for task in _tasks(db, local_date):
            if task['status'] != 'open':
                continue
            start = _window(local_date, task['start_time'], now.tzinfo)
            remaining = (start - now).total_seconds()
            # Trigger once during the 30-second lead window; history also prevents replays.
            if 0 <= remaining <= 30:
                cur = db.execute("INSERT OR IGNORE INTO alarm_history(task_id,event_date,edge,fired_at) VALUES(?,?,?,?)", (task['id'], local_date, 'task-start', _iso(now)))
                if cur.rowcount:
                    self._play_alarm(sound)
                    self._notify_alarm(task['title'])

    @staticmethod
    def _play_alarm(sound):
        if __import__('os').name != 'nt':
            return
        try:
            import winsound
            path = Path(__file__).resolve().parents[2] / 'frontend' / 'assets' / 'alarms' / f'{sound}.wav'
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:
            pass

    @staticmethod
    def _notify_alarm(title):
        try:
            from winotify import Notification
            Notification(app_id="FOCUS FLOW", title=title, msg=f"Time to start: {title}").show()
        except Exception:
            pass

    def _send_task_reminders(self, db, now):
        if now.tzinfo is None:
            now = now.astimezone()
        local_date = now.date().isoformat()
        setting = db.execute("SELECT value FROM settings WHERE key='notification_lead_minutes'").fetchone()
        try:
            minutes = int(__import__('json').loads(setting[0]).get('minutes', 5)) if setting else 5
        except (TypeError, ValueError, AttributeError):
            minutes = 5
        minutes = max(5, min(15, minutes))
        for task in _tasks(db, local_date):
            if task['status'] != 'open':
                continue
            start = _window(local_date, task['start_time'], now.tzinfo)
            remaining = (start - now).total_seconds()
            if 0 <= remaining <= minutes * 60:
                cur = db.execute("INSERT OR IGNORE INTO scheduled_reminder_history(task_id,local_date,notified_at) VALUES(?,?,?)", (task['id'], local_date, _iso(now)))
                if cur.rowcount:
                    self._notify_windows(f"{task['title']} starts in {max(1, int((remaining + 59)//60))} min.")

    @staticmethod
    def _notify_windows(message):
        try:
            from winotify import Notification
            Notification(app_id="FOCUS FLOW", title="Upcoming task", msg=message).show()
        except Exception:
            # Desktop toast support is Windows-only and can be unavailable in headless sessions.
            pass

    def _loop(self):
        while not self._stop.wait(self.interval):
            try:
                now = local_now()
                with _connect(self.database_path) as db:
                    db.execute("BEGIN IMMEDIATE")
                    plans = db.execute("SELECT * FROM day_plans WHERE status='running'").fetchall()
                    for plan in plans:
                        _reconcile(db, plan, now)
                    self._send_task_alarms(db, now)
                    self._send_task_reminders(db, now)
            except Exception:
                # A transient SQLite lock must not kill the local scheduler thread.
                time.sleep(0.1)
