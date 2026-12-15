from __future__ import annotations

import base64
import binascii
import json
import os
import sqlite3
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from backend.app.backup import create_backup
from backend.app.focus_enforcer import FocusEnforcer, app_catalog, is_protected, safe_process_name
from backend.app.day_planner import DayPlanWorker, continue_day, reconcile as read_day_plan, start_day
from backend.app.usage_tracker import UsageTracker, usage_summary

ROOT = Path(__file__).resolve().parents[2]


def default_data_directory():
    override = os.environ.get("FOCUS_FLOW_DATA")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return base / "NEXODEV" / "FOCUS FLOW"
    return Path.home() / ".local" / "share" / "focusflow"


DATA_DIR = default_data_directory()
DB_PATH = DATA_DIR / "focusflow.sqlite3"
FRONTEND = ROOT / "frontend"
app = FastAPI(title="FOCUS FLOW Local API", version="0.2.0")
enforcer = FocusEnforcer(DB_PATH)
day_plan_worker = None
usage_tracker = None


def migrate_legacy_database():
    """Copy old app-folder data to the per-user location without deleting the original."""
    if os.environ.get("FOCUS_FLOW_DATA"):
        return False
    legacy = ROOT / "data" / "focusflow.sqlite3"
    if DB_PATH.exists() or not legacy.is_file() or legacy.resolve() == DB_PATH.resolve():
        return False
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary = DATA_DIR / "focusflow.migrating.sqlite3"
    try:
        source = sqlite3.connect(legacy, timeout=10)
        target = sqlite3.connect(temporary, timeout=10)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        os.replace(temporary, DB_PATH)
        return True
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def redirect_to_focus_page():
    url = os.environ.get('FOCUS_FLOW_FOCUS_URL', 'http://127.0.0.1:8765/?focus=redirected')
    webbrowser.open(url, new=0, autoraise=True)


enforcer.redirect_callback = redirect_to_focus_page


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA journal_mode = WAL")
    return db


def migrate():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS tasks(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
          due_date TEXT, priority TEXT NOT NULL DEFAULT 'medium', category TEXT NOT NULL DEFAULT 'Personal',
          status TEXT NOT NULL DEFAULT 'open', estimated_minutes INTEGER, created_at TEXT NOT NULL,
          completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS important_dates(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, event_date TEXT NOT NULL,
          kind TEXT NOT NULL DEFAULT 'Personal', notes TEXT NOT NULL DEFAULT '', annual INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS focus_sessions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
          started_at TEXT NOT NULL, ended_at TEXT, duration_seconds INTEGER NOT NULL DEFAULT 0,
          status TEXT NOT NULL DEFAULT 'running', note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS day_plans(
          id INTEGER PRIMARY KEY AUTOINCREMENT, local_date TEXT NOT NULL UNIQUE,
          status TEXT NOT NULL DEFAULT 'running', phase TEXT NOT NULL DEFAULT 'waiting',
          started_at TEXT NOT NULL, completed_at TEXT,
          current_task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
          current_session_id INTEGER REFERENCES focus_sessions(id) ON DELETE SET NULL,
          next_task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
          phase_started_at TEXT, phase_ends_at TEXT, rest_started_at TEXT,
          rest_seconds INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS day_plan_notifications(
          id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id INTEGER NOT NULL REFERENCES day_plans(id) ON DELETE CASCADE,
          event_key TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL,
          UNIQUE(plan_id,event_key)
        );
        CREATE TABLE IF NOT EXISTS app_usage_daily(
          local_date TEXT NOT NULL, app_key TEXT NOT NULL, app_name TEXT NOT NULL,
          duration_seconds INTEGER NOT NULL DEFAULT 0,
          PRIMARY KEY(local_date,app_key)
        );
        CREATE TABLE IF NOT EXISTS scheduled_reminder_history(
          task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
          local_date TEXT NOT NULL, notified_at TEXT NOT NULL,
          PRIMARY KEY(task_id,local_date)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS one_running_focus ON focus_sessions(status) WHERE status IN ('running','paused');
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS restricted_apps(id INTEGER PRIMARY KEY AUTOINCREMENT, display_name TEXT NOT NULL, process_name TEXT NOT NULL UNIQUE, exe_path TEXT NOT NULL DEFAULT '', enabled INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS alarm_history(id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, event_date TEXT NOT NULL, edge TEXT NOT NULL, fired_at TEXT NOT NULL, UNIQUE(task_id,event_date,edge));
        INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES(1, datetime('now'));
        """)
        cols = {r[1] for r in db.execute("PRAGMA table_info(tasks)")}
        for name, sql in {"start_time":"TEXT", "end_time":"TEXT", "alarm_start":"INTEGER NOT NULL DEFAULT 0", "alarm_end":"INTEGER NOT NULL DEFAULT 0", "alarm_sound":"TEXT NOT NULL DEFAULT 'gentle'"}.items():
            if name not in cols: db.execute("ALTER TABLE tasks ADD COLUMN %s %s" % (name, sql))
        db.execute("INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES(2, datetime('now'))")
        focus_cols = {r[1] for r in db.execute("PRAGMA table_info(focus_sessions)")}
        if "target_seconds" not in focus_cols:
            db.execute("ALTER TABLE focus_sessions ADD COLUMN target_seconds INTEGER NOT NULL DEFAULT 0")
        db.execute("INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES(3, datetime('now'))")


@app.on_event("startup")
def startup():
    global day_plan_worker, usage_tracker
    migrate_legacy_database()
    migrate()
    enforcer.enabled = configure_enforcement_default()
    enforcer.start()
    day_plan_worker = DayPlanWorker(DB_PATH)
    day_plan_worker.start()
    usage_tracker = UsageTracker(DB_PATH)
    usage_tracker.start()


@app.on_event("shutdown")
def shutdown():
    if day_plan_worker:
        day_plan_worker.stop()
    if usage_tracker:
        usage_tracker.stop()
    enforcer.stop()


def clean_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and not (origin.startswith("http://127.0.0.1") or origin.startswith("http://localhost")):
        raise HTTPException(status_code=403, detail="Only the local application origin is allowed.")


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    due_date: Optional[str] = None
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")
    category: str = Field(default="Personal", max_length=80)
    estimated_minutes: Optional[int] = Field(default=None, ge=1, le=10080)
    start_time: Optional[str] = None
    end_time: Optional[str] = None


class AppRuleIn(BaseModel):
    process_name: str = Field(min_length=1, max_length=180)
    exe_path: str = Field(default="", max_length=1024)


class DateIn(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    event_date: str
    kind: str = Field(default="Personal", max_length=80)
    notes: str = Field(default="", max_length=2000)
    annual: bool = False


class SettingIn(BaseModel):
    value: dict


class WallpaperIn(BaseModel):
    data_url: str = Field(min_length=1, max_length=12_000_000)


def task_dict(row):
    return dict(row)


@app.get("/api/health")
def health():
    return {"ok": True, "database": str(DB_PATH.name), "version": "0.1.0"}


@app.get("/api/tasks")
def tasks():
    with connect() as db:
        return [task_dict(r) for r in db.execute("SELECT * FROM tasks ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, due_date IS NULL, due_date, id DESC")]


@app.post("/api/tasks")
def create_task(data: TaskIn, request: Request):
    clean_origin(request)
    title = data.title.strip()
    if not title:
        raise HTTPException(422, "Task title cannot be blank.")
    if bool(data.start_time) != bool(data.end_time): raise HTTPException(422, "Set both task times.")
    if data.due_date:
        try: datetime.strptime(data.due_date, "%Y-%m-%d")
        except ValueError: raise HTTPException(422, "Date must use YYYY-MM-DD format.")
    for value in (data.start_time, data.end_time):
        if value:
            try: datetime.strptime(value, "%H:%M")
            except ValueError: raise HTTPException(422, "Task times must use the Windows local HH:MM clock format.")
    if data.start_time and (data.start_time >= data.end_time or not data.due_date): raise HTTPException(422, "Choose a date and a valid start/end time.")
    if data.estimated_minutes is None and not (data.start_time and data.end_time):
        raise HTTPException(422, "Add an estimate, or provide both task start and end times.")
    with connect() as db:
        if data.due_date and db.execute("SELECT 1 FROM day_plans WHERE local_date=?", (data.due_date,)).fetchone():
            raise HTTPException(409, "This day's plan has already started. Add new tasks to another day.")
        cur = db.execute("INSERT INTO tasks(title,description,due_date,priority,category,estimated_minutes,created_at,start_time,end_time) VALUES(?,?,?,?,?,?,?,?,?)", (title, data.description.strip(), data.due_date, data.priority, data.category.strip() or "Personal", data.estimated_minutes, datetime.now(timezone.utc).isoformat(), data.start_time, data.end_time))
        return task_dict(db.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone())


@app.patch("/api/tasks/{task_id}")
def update_task(task_id: int, payload: dict, request: Request):
    clean_origin(request)
    allowed = {"title", "description", "due_date", "priority", "category", "estimated_minutes", "status", "start_time", "end_time"}
    data = {k: v for k, v in payload.items() if k in allowed}
    if "title" in data and (not isinstance(data["title"], str) or not data["title"].strip()):
        raise HTTPException(422, "Task title cannot be blank.")
    if "status" in data and data["status"] not in ("open", "done"):
        raise HTTPException(422, "Invalid task status.")
    if not data:
        raise HTTPException(400, "No editable fields were supplied.")
    if "status" in data:
        data["completed_at"] = datetime.now(timezone.utc).isoformat() if data["status"] == "done" else None
    fields = ",".join(f"{k}=?" for k in data)
    with connect() as db:
        existing = db.execute("SELECT due_date,start_time,end_time FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Task not found.")
        scheduled = bool(existing["start_time"] and existing["end_time"])
        day_started = bool(existing["due_date"] and db.execute("SELECT 1 FROM day_plans WHERE local_date=?", (existing["due_date"],)).fetchone())
        if scheduled and "status" in data:
            raise HTTPException(409, "Scheduled tasks are completed automatically when their Focus block ends.")
        if day_started and (scheduled or set(data) != {"status", "completed_at"}):
            raise HTTPException(409, "Only unscheduled tasks may be completed manually while a day plan is running.")
        cur = db.execute(f"UPDATE tasks SET {fields} WHERE id=?", (*data.values(), task_id))
        if not cur.rowcount:
            raise HTTPException(404, "Task not found.")
        return task_dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, request: Request):
    clean_origin(request)
    with connect() as db:
        existing = db.execute("SELECT due_date FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Task not found.")
        if existing["due_date"] and db.execute("SELECT 1 FROM day_plans WHERE local_date=?", (existing["due_date"],)).fetchone():
            raise HTTPException(409, "Tasks in a started day plan cannot be deleted while the plan is running.")
        cur = db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        if not cur.rowcount:
            raise HTTPException(404, "Task not found.")
    return {"ok": True}


@app.get("/api/day-plan")
def day_plan_state(local_date: Optional[str] = None):
    key = local_date or datetime.now().astimezone().date().isoformat()
    try: datetime.strptime(key, "%Y-%m-%d")
    except ValueError: raise HTTPException(422, "Date must use YYYY-MM-DD format.")
    return read_day_plan(DB_PATH, key)


@app.post("/api/day-plan/start")
def day_plan_start(request: Request):
    clean_origin(request)
    try: return start_day(DB_PATH)
    except ValueError as exc: raise HTTPException(409, str(exc))


@app.post("/api/day-plan/continue")
def day_plan_continue(request: Request):
    clean_origin(request)
    try: return continue_day(DB_PATH)
    except ValueError as exc: raise HTTPException(409, str(exc))


@app.get("/api/notifications")
def notifications():
    """Return persisted day-plan notices, task reminders and task-start alarms newest first."""
    with connect() as db:
        rows = db.execute("""
          SELECT id, title, message, created_at, kind FROM (
            SELECT n.id AS id, 'Daily plan' AS title, n.message AS message,
                   n.created_at AS created_at, 'day-plan' AS kind
              FROM day_plan_notifications n
            UNION ALL
            SELECT r.rowid AS id, t.title AS title,
                   'Upcoming task · starts at ' || COALESCE(t.start_time,'scheduled time') AS message,
                   r.notified_at AS created_at, 'reminder' AS kind
              FROM scheduled_reminder_history r JOIN tasks t ON t.id=r.task_id
            UNION ALL
            SELECT a.rowid AS id, t.title AS title,
                   'Time to start: ' || t.title AS message,
                   a.fired_at AS created_at, 'alarm' AS kind
              FROM alarm_history a JOIN tasks t ON t.id=a.task_id
          ) ORDER BY created_at DESC, kind, id DESC LIMIT 500
        """).fetchall()
    return [dict(row) for row in rows]


@app.delete("/api/notifications/{kind}/{notification_id}")
def delete_notification(kind: str, notification_id: int, request: Request):
    clean_origin(request)
    if kind not in ("day-plan", "reminder", "alarm"):
        raise HTTPException(404, "Notification not found.")
    tables = {"day-plan": ("day_plan_notifications", "id"),
              "reminder": ("scheduled_reminder_history", "rowid"),
              "alarm": ("alarm_history", "rowid")}
    table, identity = tables[kind]
    with connect() as db:
        cur = db.execute(f"DELETE FROM {table} WHERE {identity}=?", (notification_id,))
        if not cur.rowcount:
            raise HTTPException(404, "Notification not found.")
    return {"ok": True}


@app.get("/api/usage/apps")
def app_usage(local_date: Optional[str] = None):
    key = local_date or datetime.now().astimezone().date().isoformat()
    try: datetime.strptime(key, "%Y-%m-%d")
    except ValueError: raise HTTPException(422, "Date must use YYYY-MM-DD format.")
    return usage_summary(DB_PATH, key, os.name == "nt")


def read_enforcement_setting():
    try:
        with connect() as db:
            row=db.execute("SELECT value FROM settings WHERE key='enforcement_enabled'").fetchone()
            return bool(json.loads(row[0])) if row else False
    except Exception: return False


def configure_enforcement_default():
    """Respect an explicit arm/unlock choice; arm saved rules by default on Windows."""
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key='enforcement_enabled'").fetchone()
        if row is not None:
            try:
                return bool(json.loads(row[0]))
            except (TypeError, ValueError):
                return False
        has_rules = db.execute("SELECT 1 FROM restricted_apps WHERE enabled=1 LIMIT 1").fetchone()
        should_arm = os.name == 'nt' and has_rules is not None
        if should_arm:
            db.execute("INSERT INTO settings(key,value) VALUES('enforcement_enabled','true')")
        return should_arm

@app.post("/api/apps/pick")
def pick_app(request: Request):
    clean_origin(request)
    if os.name != 'nt': raise HTTPException(501,"The native executable picker is available only on Windows.")
    try:
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk(); root.withdraw(); root.attributes('-topmost',True)
        chosen=filedialog.askopenfilename(title="Choose an application to limit during focus",filetypes=[("Windows applications","*.exe")])
        root.destroy()
        return {"exe_path":chosen}
    except Exception as exc: raise HTTPException(500,"Could not open the Windows file picker: %s" % exc)

@app.get("/api/apps/catalog")
def catalog(): return {"supported": os.name == "nt", "apps": app_catalog()}

@app.get("/api/apps/blocked")
def list_blocked():
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM restricted_apps ORDER BY display_name")]

@app.post("/api/apps/blocked")
def add_blocked(payload: dict, request: Request):
    clean_origin(request); path=str(payload.get('exe_path','')).strip(); name=safe_process_name(path)
    if is_protected(name): raise HTTPException(400,"This system, security or recovery process is protected.")
    if not name.endswith('.exe') or not path.lower().endswith('.exe'): raise HTTPException(422,"Choose an executable ending in .exe.")
    if os.name=='nt' and not Path(path).is_file(): raise HTTPException(422,"The selected executable path no longer exists.")
    with connect() as db:
        db.execute("INSERT INTO restricted_apps(display_name,process_name,exe_path,enabled) VALUES(?,?,?,1) ON CONFLICT(process_name) DO UPDATE SET exe_path=excluded.exe_path,enabled=1",(Path(name).stem,name,str(payload.get('exe_path',''))))
        setting = db.execute("SELECT value FROM settings WHERE key='enforcement_enabled'").fetchone()
        if setting is None and os.name == 'nt':
            enforcer.enabled = True
            db.execute("INSERT INTO settings(key,value) VALUES('enforcement_enabled','true')")
        return dict(db.execute("SELECT * FROM restricted_apps WHERE process_name=?",(name,)).fetchone())

@app.delete("/api/apps/blocked/{app_id}")
def delete_blocked(app_id:int, request:Request):
    clean_origin(request)
    with connect() as db:
        cur=db.execute("DELETE FROM restricted_apps WHERE id=?",(app_id,))
        if not cur.rowcount: raise HTTPException(404,"Selected application not found.")
    return {"ok":True}

@app.get("/api/enforcement")
def enforcement_status():
    """Return truthful platform, arming, and current-session enforcement state."""
    with connect() as db:
        now = datetime.now()
        clock_date, clock_time = now.strftime('%Y-%m-%d'), now.strftime('%H:%M')
        running_session = db.execute("SELECT id,task_id FROM focus_sessions WHERE status='running' ORDER BY id DESC LIMIT 1").fetchone()
        day_plan = db.execute("SELECT phase,status FROM day_plans WHERE local_date=?", (clock_date,)).fetchone()
        row = None
        if running_session and running_session['task_id'] is not None:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (running_session['task_id'],)).fetchone()
        if row is None and not day_plan:
            row = db.execute("SELECT * FROM tasks WHERE due_date=? AND start_time<=? AND end_time>? AND status='open' ORDER BY id LIMIT 1", (clock_date, clock_time, clock_time)).fetchone()
        app_count = db.execute("SELECT COUNT(*) FROM restricted_apps WHERE enabled=1").fetchone()[0]
        supported = os.name == 'nt'
        has_active_work = bool(running_session or row)
        active = bool(supported and enforcer.enabled and has_active_work and app_count)
        phase = 'unsupported' if not supported else ('off' if not enforcer.enabled else ('active' if active else ('no_apps' if has_active_work and app_count == 0 else 'waiting')))
        return {"enabled":enforcer.enabled,"active":active,"phase":phase,"supported":supported,
                "session_active":bool(running_session),"focus_session_id":running_session['id'] if running_session else None,
                "active_task":dict(row) if row else None,"selected_app_count":app_count,
                "local_time":now.astimezone().isoformat(timespec='seconds'),"emergency_unlock":True}

@app.put("/api/enforcement")
def set_enforcement(payload:dict, request:Request):
    clean_origin(request); enabled=bool(payload.get('enabled'))
    if enabled and os.name!='nt': raise HTTPException(501,"Application limiting is available only on Windows.")
    enforcer.enabled=enabled
    with connect() as db: db.execute("INSERT INTO settings(key,value) VALUES('enforcement_enabled',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(enabled),))
    return {"enabled":enabled,"emergency_unlock":True}

@app.get("/api/dates")
def important_dates():
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM important_dates ORDER BY event_date")]


@app.post("/api/dates")
def create_date(data: DateIn, request: Request):
    clean_origin(request)
    try:
        datetime.strptime(data.event_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(422, "Date must use YYYY-MM-DD format.")
    with connect() as db:
        cur = db.execute("INSERT INTO important_dates(title,event_date,kind,notes,annual) VALUES(?,?,?,?,?)", (data.title.strip(), data.event_date, data.kind.strip() or "Personal", data.notes.strip(), int(data.annual)))
        return dict(db.execute("SELECT * FROM important_dates WHERE id=?", (cur.lastrowid,)).fetchone())


@app.delete("/api/dates/{date_id}")
def delete_date(date_id: int, request: Request):
    clean_origin(request)
    with connect() as db:
        cur = db.execute("DELETE FROM important_dates WHERE id=?", (date_id,))
        if not cur.rowcount:
            raise HTTPException(404, "Date not found.")
    return {"ok": True}


@app.get("/api/focus")
def focus_state():
    with connect() as db:
        row = db.execute("SELECT * FROM focus_sessions WHERE status IN ('running','paused') ORDER BY id DESC LIMIT 1").fetchone()
        total = db.execute("SELECT COALESCE(SUM(duration_seconds),0) FROM focus_sessions WHERE status='done'").fetchone()[0]
        return {"active": dict(row) if row else None, "total_seconds": total}


@app.post("/api/focus/start")
def focus_start(payload: dict, request: Request):
    clean_origin(request)
    with connect() as db:
        existing = db.execute("SELECT id FROM focus_sessions WHERE status IN ('running','paused')").fetchone()
        if existing:
            raise HTTPException(409, "A focus session is already active.")
        today = datetime.now().astimezone().date().isoformat()
        day_plan = db.execute("SELECT phase,status FROM day_plans WHERE local_date=?", (today,)).fetchone()
        if day_plan and day_plan["status"] == "running":
            raise HTTPException(409, "The daily plan controls Focus and rest right now. Continue the plan instead of starting a separate session.")
        task_id = payload.get("task_id")
        if task_id is not None and not db.execute("SELECT id FROM tasks WHERE id=?", (task_id,)).fetchone():
            raise HTTPException(404, "Selected task not found.")
        target_seconds = payload.get("target_seconds", 1500)
        if not isinstance(target_seconds, int) or target_seconds < 0 or target_seconds > 86400:
            raise HTTPException(422, "Focus duration must be between 0 and 24 hours.")
        cur = db.execute("INSERT INTO focus_sessions(task_id,started_at,status,target_seconds) VALUES(?,?,'running',?)", (task_id, datetime.now(timezone.utc).isoformat(), target_seconds))
        has_rules = db.execute("SELECT 1 FROM restricted_apps WHERE enabled=1 LIMIT 1").fetchone() is not None
        if has_rules and os.name == 'nt':
            enforcer.enabled = True
            db.execute("INSERT INTO settings(key,value) VALUES('enforcement_enabled','true') ON CONFLICT(key) DO UPDATE SET value='true'")
        return dict(db.execute("SELECT * FROM focus_sessions WHERE id=?", (cur.lastrowid,)).fetchone())


@app.post("/api/focus/{session_id}/{action}")
def focus_action(session_id: int, action: str, request: Request):
    clean_origin(request)
    if action not in ("pause", "resume", "stop"):
        raise HTTPException(404, "Unsupported focus action.")
    with connect() as db:
        row = db.execute("SELECT * FROM focus_sessions WHERE id=? AND status IN ('running','paused')", (session_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Active session not found.")
        managed = db.execute("SELECT 1 FROM day_plans WHERE current_session_id=? AND status='running'", (session_id,)).fetchone()
        if managed:
            raise HTTPException(409, "This Focus timer is managed by the daily plan and will end at its scheduled time.")
        now = datetime.now(timezone.utc)
        data = dict(row)
        status = data["status"]
        seconds = data["duration_seconds"]
        if status == "running":
            started = datetime.fromisoformat(data["started_at"])
            seconds += max(0, int((now - started).total_seconds()))
        if action == "pause":
            new_status, started_at, ended_at = "paused", data["started_at"], None
        elif action == "resume":
            new_status, started_at, ended_at = "running", now.isoformat(), None
        else:
            new_status, started_at, ended_at = "done", data["started_at"], now.isoformat()
        db.execute("UPDATE focus_sessions SET status=?,started_at=?,ended_at=?,duration_seconds=? WHERE id=?", (new_status, started_at, ended_at, seconds, session_id))
        return dict(db.execute("SELECT * FROM focus_sessions WHERE id=?", (session_id,)).fetchone())


@app.get("/api/focus/history")
def focus_history(limit: int = 12):
    limit = max(1, min(int(limit), 100))
    with connect() as db:
        rows = db.execute("""SELECT f.id,f.task_id,f.started_at,f.ended_at,f.duration_seconds,f.status,
            COALESCE(t.title,'Free focus') AS task_title FROM focus_sessions f
            LEFT JOIN tasks t ON t.id=f.task_id ORDER BY f.id DESC LIMIT ?""", (limit,)).fetchall()
        out=[]
        for row in rows:
            item=dict(row)
            if item['status']=='running' and item['started_at']:
                try: item['duration_seconds'] += max(0,int((datetime.now(timezone.utc)-datetime.fromisoformat(item['started_at'])).total_seconds()))
                except (ValueError, TypeError): pass
            out.append(item)
        return out


@app.get("/api/analytics")
def analytics():
    with connect() as db:
        total, done = db.execute("SELECT COUNT(*), COALESCE(SUM(status='done'),0) FROM tasks").fetchone()
        focus = db.execute("SELECT COALESCE(SUM(duration_seconds),0) FROM focus_sessions WHERE status='done'").fetchone()[0]
        local_today = datetime.now().astimezone().date()
        week_start = (local_today - timedelta(days=6)).isoformat()
        week_end = local_today.isoformat()
        weekly_rows = db.execute("SELECT date(ended_at,'localtime') AS day, SUM(duration_seconds) AS seconds FROM focus_sessions WHERE status='done' AND date(ended_at,'localtime') BETWEEN ? AND ? GROUP BY date(ended_at,'localtime')", (week_start, week_end)).fetchall()
        weekly_focus = {r["day"]: r["seconds"] for r in weekly_rows if r["day"]}
        week = sum(weekly_focus.values())
        overdue = db.execute("SELECT COUNT(*) FROM tasks WHERE status='open' AND due_date < date('now','localtime')").fetchone()[0]
        today_seconds = weekly_focus.get(datetime.now().strftime('%Y-%m-%d'), 0)
        sessions = db.execute("SELECT COUNT(*) FROM focus_sessions WHERE status='done'").fetchone()[0]
        year = datetime.now().astimezone().year
        daily_focus = {}
        for session in db.execute("SELECT started_at,duration_seconds,status FROM focus_sessions"):
            if not session["started_at"]: continue
            try:
                started = datetime.fromisoformat(session["started_at"])
                if started.tzinfo is None: started = started.replace(tzinfo=timezone.utc)
                key = started.astimezone().date().isoformat()
                if started.astimezone().year == year:
                    seconds = int(session["duration_seconds"] or 0)
                    if session["status"] == "running": seconds += max(0, int((datetime.now(timezone.utc) - started.astimezone(timezone.utc)).total_seconds()))
                    daily_focus[key] = daily_focus.get(key, 0) + seconds
            except (TypeError, ValueError): continue
        return {"task_count": total, "completed_count": done, "completion_rate": round((done / total * 100) if total else 0), "focus_seconds": focus, "week_focus_seconds": week, "today_focus_seconds": today_seconds, "completed_sessions": sessions, "weekly_focus": weekly_focus, "daily_focus": daily_focus, "activity_year": year, "overdue_count": overdue, "source": "local records"}
        

APPEARANCE_TYPES = {"simple", "wallpaper"}
APPEARANCE_MODES = {"dark", "light"}
APPEARANCE_ACCENTS = {"orange", "green", "red", "blue", "yellow", "purple", "pink"}
WALLPAPER_URL = "/api/settings/wallpaper"
MAX_WALLPAPER_BYTES = 8 * 1024 * 1024
WALLPAPER_MIMES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


def normalize_appearance(value, fallback=None):
    if not isinstance(value, dict):
        raise HTTPException(422, "Appearance settings must be an object.")
    previous = fallback if isinstance(fallback, dict) else {}
    legacy_candidate = value.get("name", previous.get("name", ""))
    legacy_name = legacy_candidate if isinstance(legacy_candidate, str) else ""
    theme_type = value.get("type", previous.get("type"))
    if theme_type is None:
        theme_type = "wallpaper" if legacy_name == "glass" else "simple"
    mode = value.get("mode", previous.get("mode"))
    if mode is None:
        mode = "light" if legacy_name == "light" else "dark"
    accent = value.get("accent", previous.get("accent", "orange"))
    wallpaper_url = value.get("wallpaper_url", previous.get("wallpaper_url"))
    if theme_type not in APPEARANCE_TYPES:
        raise HTTPException(422, "Choose Simple or Wallpaper style.")
    if mode not in APPEARANCE_MODES:
        raise HTTPException(422, "Choose Dark or Light text mode.")
    if accent not in APPEARANCE_ACCENTS:
        raise HTTPException(422, "Choose one of the five available accent colors.")
    if wallpaper_url not in (None, WALLPAPER_URL):
        raise HTTPException(422, "Wallpaper paths are managed by the local wallpaper uploader.")
    return {"type": theme_type, "mode": mode, "accent": accent, "wallpaper_url": wallpaper_url}


WALLPAPER_DIR_NAME = "wallpapers"
WALLPAPER_LIMIT = 5


def _gallery_dir():
    return DATA_DIR / WALLPAPER_DIR_NAME


def _gallery_metadata_path():
    return _gallery_dir() / "gallery.json"


def _load_wallpaper_gallery(migrate_legacy=True):
    """Return persisted gallery entries, importing the old singleton on first access."""
    folder = _gallery_dir()
    folder.mkdir(parents=True, exist_ok=True)
    metadata_path = _gallery_metadata_path()
    try:
        items = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(items, list):
            items = []
    except (OSError, ValueError):
        items = []
    items = [item for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)
             and isinstance(item.get("name"), str) and isinstance(item.get("ext"), str)
             and item["ext"] in WALLPAPER_MIMES.values() and (folder / (item["id"] + item["ext"])).is_file()]
    if migrate_legacy and not items:
        legacy = _wallpaper_file()
        if legacy is not None:
            image_id = __import__("uuid").uuid4().hex
            target = folder / (image_id + legacy.suffix)
            os.replace(legacy, target)
            items = [{"id": image_id, "name": legacy.name, "ext": legacy.suffix, "created": target.stat().st_mtime}]
    items.sort(key=lambda item: item.get("created", 0), reverse=True)
    items = items[:WALLPAPER_LIMIT]
    if items:
        metadata_path.write_text(json.dumps(items), encoding="utf-8")
    elif metadata_path.exists():
        metadata_path.write_text("[]", encoding="utf-8")
    return items


def _wallpaper_file(extension=None):
    for ext in WALLPAPER_MIMES.values():
        if extension is not None and ext != extension:
            continue
        candidate = DATA_DIR / ("theme-wallpaper" + ext)
        if candidate.is_file():
            return candidate
    return None


def _selected_wallpaper_id():
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key='selected_wallpaper_id'").fetchone()
        return json.loads(row[0]) if row else None


@app.get("/api/settings/wallpapers")
def list_wallpapers():
    appearance = read_settings()["appearance"]
    selected = _selected_wallpaper_id() if appearance.get("wallpaper_url") == WALLPAPER_URL else None
    if selected is None and appearance.get("wallpaper_url") == WALLPAPER_URL:
        items = _load_wallpaper_gallery()
        selected = items[0]["id"] if items else None
    else:
        items = _load_wallpaper_gallery()
    return [{"id": item["id"], "name": item["name"], "selected": item["id"] == selected,
             "url": f"/api/settings/wallpapers/{item['id']}"} for item in items]


@app.get("/api/settings/wallpapers/{wallpaper_id}")
def read_gallery_wallpaper(wallpaper_id: str):
    items = _load_wallpaper_gallery()
    item = next((entry for entry in items if entry["id"] == wallpaper_id), None)
    if item is None:
        raise HTTPException(404, "Wallpaper not found.")
    return FileResponse(_gallery_dir() / (item["id"] + item["ext"]),
                        media_type=next(mime for mime, ext in WALLPAPER_MIMES.items() if ext == item["ext"]),
                        headers={"Cache-Control": "no-cache"})


@app.post("/api/settings/wallpapers/{wallpaper_id}/select")
def select_wallpaper(wallpaper_id: str, request: Request):
    clean_origin(request)
    items = _load_wallpaper_gallery()
    item = next((entry for entry in items if entry["id"] == wallpaper_id), None)
    if item is None:
        raise HTTPException(404, "Wallpaper not found.")
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key='appearance'").fetchone()
        if row is None:
            row = db.execute("SELECT value FROM settings WHERE key='theme'").fetchone()
        appearance = normalize_appearance({}, json.loads(row[0]) if row else {})
        appearance.update(type="wallpaper", wallpaper_url=WALLPAPER_URL)
        db.execute("INSERT INTO settings(key,value) VALUES('appearance',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(appearance),))
        db.execute("INSERT INTO settings(key,value) VALUES('selected_wallpaper_id',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(wallpaper_id),))
    return {"ok": True, "id": wallpaper_id}


@app.delete("/api/settings/wallpapers/{wallpaper_id}")
def delete_gallery_wallpaper(wallpaper_id: str, request: Request):
    clean_origin(request)
    items = _load_wallpaper_gallery()
    item = next((entry for entry in items if entry["id"] == wallpaper_id), None)
    if item is None:
        raise HTTPException(404, "Wallpaper not found.")
    ( _gallery_dir() / (item["id"] + item["ext"])).unlink(missing_ok=True)
    remaining = [entry for entry in items if entry["id"] != wallpaper_id]
    _gallery_metadata_path().write_text(json.dumps(remaining), encoding="utf-8")
    if _selected_wallpaper_id() == wallpaper_id:
        with connect() as db:
            db.execute("DELETE FROM settings WHERE key='selected_wallpaper_id'")
            row = db.execute("SELECT value FROM settings WHERE key='appearance'").fetchone()
            previous = json.loads(row[0]) if row else {}
            appearance = normalize_appearance({}, previous)
            appearance["wallpaper_url"] = None
            db.execute("INSERT INTO settings(key,value) VALUES('appearance',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(appearance),))
    return {"ok": True}


@app.get("/api/settings/wallpaper")
def read_wallpaper():
    appearance = read_settings()["appearance"]
    image_path = None
    if appearance.get("wallpaper_url") == WALLPAPER_URL:
        items = _load_wallpaper_gallery()
        selected = _selected_wallpaper_id()
        item = next((entry for entry in items if entry["id"] == selected), None)
        if item is None and items:
            item = items[0]
        if item:
            image_path = _gallery_dir() / (item["id"] + item["ext"])
        else:
            image_path = _wallpaper_file()
    if image_path is None:
        raise HTTPException(404, "No user wallpaper has been saved.")
    media_type = next(mime for mime, ext in WALLPAPER_MIMES.items() if image_path.suffix == ext)
    return FileResponse(image_path, media_type=media_type, headers={"Cache-Control": "no-cache"})


@app.post("/api/settings/wallpaper", status_code=201)
def upload_wallpaper(data: WallpaperIn, request: Request):
    clean_origin(request)
    header, separator, encoded = data.data_url.partition(",")
    mime = header[5:-7] if separator and header.startswith("data:") and header.endswith(";base64") else ""
    extension = WALLPAPER_MIMES.get(mime)
    if extension is None:
        raise HTTPException(422, "Choose a PNG, JPEG or WebP image.")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "The selected image is not valid base64 data.")
    if len(image_bytes) > MAX_WALLPAPER_BYTES:
        raise HTTPException(413, "Wallpaper images must be 8 MiB or smaller.")
    signature_ok = ((extension == ".png" and image_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
        or (extension == ".jpg" and image_bytes.startswith(b"\xff\xd8\xff"))
        or (extension == ".webp" and len(image_bytes) >= 12 and image_bytes.startswith(b"RIFF") and image_bytes[8:12] == b"WEBP"))
    if not signature_ok:
        raise HTTPException(422, "The selected file does not match its declared image type.")
    items = _load_wallpaper_gallery()
    image_id = __import__("uuid").uuid4().hex
    folder = _gallery_dir()
    target = folder / (image_id + extension)
    try:
        target.write_bytes(image_bytes)
        items.insert(0, {"id": image_id, "name": f"wallpaper{extension}", "ext": extension, "created": target.stat().st_mtime})
        items.sort(key=lambda item: item.get("created", 0), reverse=True)
        for old in items[WALLPAPER_LIMIT:]:
            (folder / (old["id"] + old["ext"])).unlink(missing_ok=True)
        items = items[:WALLPAPER_LIMIT]
        _gallery_metadata_path().write_text(json.dumps(items), encoding="utf-8")
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(500, "Could not save the wallpaper in the local data folder.") from exc
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key='appearance'").fetchone()
        if row is None:
            row = db.execute("SELECT value FROM settings WHERE key='theme'").fetchone()
        appearance = normalize_appearance({}, json.loads(row[0]) if row else {})
        appearance.update(type="wallpaper", wallpaper_url=WALLPAPER_URL)
        db.execute("INSERT INTO settings(key,value) VALUES('appearance',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(appearance),))
        db.execute("INSERT INTO settings(key,value) VALUES('selected_wallpaper_id',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(image_id),))
    return {"ok": True, "url": WALLPAPER_URL, "size_bytes": len(image_bytes), "id": image_id}


@app.delete("/api/settings/wallpaper")
def delete_wallpaper(request: Request):
    clean_origin(request)
    with connect() as db:
        row = db.execute("SELECT value FROM settings WHERE key='appearance'").fetchone()
        if row is None:
            row = db.execute("SELECT value FROM settings WHERE key='theme'").fetchone()
        appearance = normalize_appearance({}, json.loads(row[0]) if row else {})
        appearance["wallpaper_url"] = None
        db.execute("INSERT INTO settings(key,value) VALUES('appearance',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(appearance),))
        db.execute("DELETE FROM settings WHERE key='selected_wallpaper_id'")
    for extension in WALLPAPER_MIMES.values():
        (DATA_DIR / ("theme-wallpaper" + extension)).unlink(missing_ok=True)
    for item in _load_wallpaper_gallery():
        (_gallery_dir() / (item["id"] + item["ext"])).unlink(missing_ok=True)
    _gallery_metadata_path().write_text("[]", encoding="utf-8")
    return {"ok": True}


@app.get("/api/settings")
def read_settings():
    with connect() as db:
        settings = {r["key"]: json.loads(r["value"]) for r in db.execute("SELECT key,value FROM settings")}
    if "appearance" not in settings:
        settings["appearance"] = normalize_appearance(settings.get("theme", {}))
    else:
        settings["appearance"] = normalize_appearance(settings["appearance"])
    return settings


@app.put("/api/settings/{key}")
def save_setting(key: str, data: SettingIn, request: Request):
    clean_origin(request)
    if key not in ("theme", "appearance", "dashboard", "notification_lead_minutes", "task_alarm_sound", "wallpaper_builtin"):
        raise HTTPException(400, "Unsupported setting.")
    if key in ("theme", "appearance"):
        with connect() as db:
            previous_row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            if previous_row is None and key == "appearance":
                previous_row = db.execute("SELECT value FROM settings WHERE key='theme'").fetchone()
            previous = json.loads(previous_row["value"]) if previous_row else {}
            appearance = normalize_appearance(data.value, previous)
            db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(appearance)))
        return {"ok": True, "value": appearance}
    if key == "wallpaper_builtin" and (not isinstance(data.value, dict) or data.value.get("id") not in {"orange", "black"}):
        raise HTTPException(422, "Choose one of the bundled wallpapers.")
    if key == "task_alarm_sound":
        sound = data.value.get("sound")
        if sound not in {f"gentle-{i}" for i in range(1, 6)}:
            raise HTTPException(422, "Choose one of the five available task alarm sounds.")
    if key == "notification_lead_minutes":
        minutes = data.value.get("minutes")
        if not isinstance(minutes, int) or not 5 <= minutes <= 15:
            raise HTTPException(422, "Reminder lead time must be between 5 and 15 minutes.")
    with connect() as db:
        db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(data.value)))
    return {"ok": True}


@app.get("/api/storage")
def storage_location():
    return {"data_directory": str(DATA_DIR), "database": str(DB_PATH)}


@app.delete("/api/focus/history")
def delete_focus_history(request: Request):
    clean_origin(request)
    with connect() as db:
        deleted = db.execute("DELETE FROM focus_sessions WHERE status='done'").rowcount
        return {"ok": True, "deleted": deleted, "active_sessions_preserved": True}


@app.post("/api/backup")
def backup_database(request: Request):
    clean_origin(request)
    try:
        target = create_backup(DB_PATH, DATA_DIR / "backups")
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc))
    return {"ok": True, "file": target.name}


app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

@app.get("/{path:path}")
def frontend(path: str):
    candidate = (FRONTEND / path).resolve()
    if candidate.is_file() and FRONTEND.resolve() in candidate.parents:
        return FileResponse(candidate)
    return FileResponse(FRONTEND / "index.html")
