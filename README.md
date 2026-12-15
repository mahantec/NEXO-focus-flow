# FOCUS FLOW

A local-first English productivity dashboard. The first source build includes a FastAPI local service, SQLite persistence, a Windows launcher, tasks with Today/Tomorrow/Day after tomorrow date presets, start/end times, a full month calendar, black-and-orange Focus Mode, selected executable-path restrictions on Windows, themes, locally derived task/focus summaries and ten original SVG assets, an instrument-style Focus console with 15/25/45/60/90-minute presets plus task-linked durations from scheduled times or required estimates, automatic completion, weekly focus charts, task-completion visuals and a local session history, five synthesized gentle task-start alarms with selectable previews, and client-side annual stats-card sharing. All records remain on the local computer by default.

## Run on Windows

1. Install Python **3.9–3.13** and ensure the Python launcher/PATH is available.
2. Double-click `run.bat` and approve the Windows UAC prompt. The launcher restarts itself as Administrator so the process monitor can close selected apps even when they run elevated. It creates `.venv`, installs the backend requirements (including `psutil`), initializes the SQLite database, starts the local service and opens `http://127.0.0.1:8765`. If UAC is declined, the launcher exits.
3. User data is stored outside the program folder at `%LOCALAPPDATA%\NEXODEV\FOCUS FLOW\focusflow.sqlite3`; database backups are kept in that user-data folder's `backups` subfolder. On other operating systems, the default is `~/.local/share/focusflow`. Set `FOCUS_FLOW_DATA` to choose another location. If an older `data/focusflow.sqlite3` exists beside the program, the first launch copies it into the user profile and leaves the original untouched.

The app currently serves on loopback only. If startup reports that port 8765 is busy or the health check times out, inspect the existing process before starting another copy. The launcher currently detects readiness but does not yet implement a robust cross-process singleton or managed stop control.

## Run for development

```bash
python -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt  # Windows: .venv\\Scripts\\python.exe -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` in a browser. No Node.js or internet connection is required by the frontend after the Python packages have been installed.

Run the automated enforcement regressions with `python -m unittest discover -s tests`.

## Current boundaries

This is an initial functional slice, not completion of the entire supplied specification. The bundled app currently provides task CRUD/status, date add/remove, focus start/pause/resume/finish, theme preference persistence, a SQLite backup endpoint and analytics derived from saved tasks/sessions. Starting a task uses the exact difference between its saved start and end times when both are present; otherwise, its required Estimate supplies the Focus duration. Selecting a task in Focus mode automatically sets that duration and hides the session-length control; Free focus keeps editable duration presets. Settings can delete completed Focus session history while preserving running/paused sessions and all tasks, dates and app paths. User records and backups live in the per-user data directory, separate from the program folder; the Settings page displays the path. Browser extension and website blocking are not included. Windows app restriction requires Windows, selected .exe paths and an active scheduled task or any running focus session. Selecting the first executable arms restrictions by default on Windows; a previously saved Emergency unlock remains respected. Scheduled tasks activate restrictions only during their saved local date/start/end window; important dates/events do not trigger app restrictions. The worker uses `psutil` (included in the requirements) to check selected paths every 0.75 seconds; when it detects a selected process, it tries to terminate it and opens the Focus Mode page in the default browser (throttled to one redirect per four seconds). The app is user-mode and reactive, not a pre-launch block, so the selected app may appear briefly. The Windows UAC prompt is necessary for terminating processes running elevated; protected/system processes remain excluded. Enforcement is inert on non-Windows hosts and still needs real-device verification. Set `FOCUS_FLOW_FOCUS_URL` if the app is served from a non-default local URL. Status reporting distinguishes armed, waiting, active, unsupported and missing-app states. The Focus session itself does not need to be linked to a task to trigger selected-app limiting. Scheduled tasks receive a separate 30-second alarm and Windows toast; the existing configurable 5–15 minute reminder remains. Annual stats cards are rendered locally and shared/downloaded as PNG. Desktop notifications beyond these task alerts, recurrence, quality evaluations, onboarding wizard, data restore flow and a robust managed shutdown/installer lifecycle are not yet delivered. These must be implemented and verified before they are represented as available.

The launcher declares Python 3.9–3.13 as its initial target. That is a stated support target, not yet a cross-version QA result; verify it on each target interpreter before calling it certified. The database uses SQLite and applies backward-compatible column additions at application startup.
