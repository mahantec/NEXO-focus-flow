"""Local foreground-app usage accounting; stores executable identity and seconds only."""
from __future__ import annotations

import ctypes
import os
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

from backend.app.focus_enforcer import is_protected, safe_process_name


def windows_foreground_app():
    """Return a compact app identity for the active Windows window, or None.

    Window text is inspected only transiently to avoid counting the FOCUS FLOW
    dashboard browser window; it is never returned, logged, or stored.
    """
    if os.name != "nt":
        return None
    try:
        import ctypes.wintypes
        import psutil

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return None
        proc_name = safe_process_name(psutil.Process(pid.value).name())
        if not proc_name or is_protected(proc_name):
            return None
        title_buffer = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))
        if title_buffer.value.strip().casefold().startswith("focus flow"):
            return None
        app_key = proc_name.casefold()
        display = Path(proc_name).stem.replace("_", " ").replace("-", " ").title()
        return {"app_key": app_key, "app_name": display}
    except Exception:
        # Access-denied/exited processes and API availability should not stop the app.
        return None


def _add_usage(database_path: str | Path, local_date: str, app: dict, seconds: int):
    if seconds <= 0:
        return
    db = sqlite3.connect(database_path, timeout=5)
    try:
        db.execute(
            "INSERT INTO app_usage_daily(local_date,app_key,app_name,duration_seconds) VALUES(?,?,?,?) "
            "ON CONFLICT(local_date,app_key) DO UPDATE SET "
            "duration_seconds=duration_seconds+excluded.duration_seconds,app_name=excluded.app_name",
            (local_date, app["app_key"], app["app_name"], int(seconds)),
        )
        db.commit()
    finally:
        db.close()


class UsageTracker:
    """One-second foreground sampler with an injectable provider/clock for tests."""

    def __init__(self, database_path: str | Path, provider=None, interval: float = 1.0, max_gap: float = 4.0, supported=None):
        self.database_path = str(database_path)
        self.provider = provider or windows_foreground_app
        self.interval = interval
        self.max_gap = max_gap
        self.supported = os.name == "nt" if supported is None else bool(supported)
        self._stop = threading.Event()
        self._thread = None
        self._last_monotonic = None
        self._last_date = None
        self._last_app = None

    def start(self):
        if not self.supported or (self._thread and self._thread.is_alive()):
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="FocusFlowAppUsage", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)
        self._thread = None
        self._flush(time.monotonic(), datetime.now().astimezone().date().isoformat())
        self._last_app = None
        self._last_monotonic = None

    def _loop(self):
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(self.interval)

    def _flush(self, monotonic_now: float, local_date: str):
        if self._last_monotonic is None or not self._last_app:
            return
        elapsed = monotonic_now - self._last_monotonic
        # Ignore suspend, lock-screen stalls and other uncertain gaps; never backfill.
        if 0 < elapsed <= self.max_gap:
            _add_usage(self.database_path, self._last_date or local_date, self._last_app, int(elapsed))

    def sample(self, monotonic_now=None, wall_now=None):
        monotonic_now = time.monotonic() if monotonic_now is None else float(monotonic_now)
        wall_now = wall_now or datetime.now().astimezone()
        local_date = wall_now.date().isoformat()
        current = self.provider() if self.supported else None
        self._flush(monotonic_now, local_date)
        self._last_monotonic = monotonic_now
        self._last_date = local_date
        self._last_app = current


def usage_summary(database_path: str | Path, local_date: str, supported: bool):
    if not supported:
        return {"supported": False, "date": local_date, "total_seconds": 0, "apps": []}
    db = sqlite3.connect(database_path, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        rows = db.execute(
            "SELECT app_key,app_name,duration_seconds FROM app_usage_daily WHERE local_date=? "
            "ORDER BY duration_seconds DESC,app_name COLLATE NOCASE",
            (local_date,),
        ).fetchall()
    finally:
        db.close()
    total = sum(max(0, int(row["duration_seconds"] or 0)) for row in rows)
    apps = [
        {
            "app_key": row["app_key"],
            "app_name": row["app_name"],
            "duration_seconds": max(0, int(row["duration_seconds"] or 0)),
            "percentage": round((int(row["duration_seconds"] or 0) / total) * 100, 1) if total else 0,
        }
        for row in rows
    ]
    return {"supported": True, "date": local_date, "total_seconds": total, "apps": apps}
