<div align="center">

# FOCUS FLOW

### Plan the day. Stay with the task. See the progress.

A local-first Windows productivity app for turning a daily schedule into focused work sessions, planned breaks, and a clear record of how the day went.

[![GitHub](https://img.shields.io/badge/GitHub-mahantec-181717?style=for-the-badge&logo=github)](https://github.com/mahantec)
[![Platform](https://img.shields.io/badge/Platform-Windows-2675D8?style=for-the-badge&logo=windows)](#run-on-windows)
[![Python](https://img.shields.io/badge/Python-3.9%E2%80%933.13%20target-3776AB?style=for-the-badge&logo=python&logoColor=white)](#requirements)
[![Local-first](https://img.shields.io/badge/Storage-Local--first-6657C8?style=for-the-badge&logo=sqlite&logoColor=white)](#your-data-stays-on-your-device)
[![Tests](https://img.shields.io/badge/Unit%20tests-42%20passing-27864B?style=for-the-badge&logo=python&logoColor=white)](#run-the-tests)

<br>

[Features](#what-you-can-do) · [How a day works](#how-a-planned-day-works) · [Install](#run-on-windows) · [Settings](#make-the-workspace-yours) · [Architecture](#inside-the-project) · [Testing](#run-the-tests)

</div>

---

## A calmer way to organize a full day

FOCUS FLOW is built for people who want more than a list of tasks. Add one task or map out the day, choose the applications you want the app to restrict during Focus, and let the schedule guide the transitions between work and rest.

The app is designed to run on your own Windows computer. Its interface is served locally, and tasks, schedules, preferences, Focus history, and usage summaries are stored on that device.

> **A simple idea:** know what you are working on, know how long it has, and make the break part of the plan too.

## What you can do

<table>
<tr>
<td width="50%" valign="top">
<h3>Plan the day</h3>
<p>Add scheduled tasks with a title, description, start time, and end time. A complete schedule is optional; even one task can be a day plan. Free tasks can also be added without assigning them a time.</p>
<a href="#daily-planning">Explore daily planning →</a>
</td>
<td width="50%" valign="top">
<h3>Focus on the current task</h3>
<p>Start a scheduled task with its actual remaining duration. FOCUS FLOW uses the difference between its start and end times instead of forcing every task into a 25-minute timer.</p>
<a href="#focus-mode-and-app-restrictions">Explore Focus Mode →</a>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>Make breaks visible</h3>
<p>Gaps between scheduled tasks become rest periods. App restrictions are off during rest, and the day can continue when the break is over.</p>
<a href="#planned-rest">See how rest works →</a>
</td>
<td width="50%" valign="top">
<h3>See the bigger picture</h3>
<p>Review the day on the Home timeline, compare weekly Focus time, browse the annual activity map, and see local foreground-app usage.</p>
<a href="#home-insights-and-sharing">Explore your progress →</a>
</td>
</tr>
</table>

## How a planned day works

```mermaid
flowchart LR
    A[Add scheduled tasks] --> B[Start Day]
    B --> C[Focus on current task]
    C --> D{Task time ended?}
    D -- Yes --> E[Task completes]
    E --> F[Planned rest]
    F --> G{More tasks today?}
    G -- Yes --> H[Continue the day]
    H --> C
    G -- No --> I[Day complete]
```

The day plan follows the computer's local clock and continues when you move to another section of the app. If you start after a task has already begun, the timer uses the remaining scheduled time and lets you know that time is running out.

### Daily planning

- Create tasks with descriptions, local dates, and start/end times.
- Use date presets such as Today, Tomorrow, and the day after tomorrow.
- Add only one task if that is all you need to plan.
- Start a day's plan once. After it has started, the app protects its schedule from edits that could disrupt the active timing.
- Let scheduled tasks complete when their planned work window ends.
- Add free tasks without a schedule. Unscheduled tasks use an estimate when started in Focus Mode.

### Planned rest

The space between two scheduled tasks determines the rest duration. A 35-minute gap becomes a 35-minute break; it is not replaced with a fixed default. Restrictions are inactive during rest. When the timer ends, the app records a notification and offers **Continue the day** for the next task.

### Focus Mode and app restrictions

Focus Mode offers a dedicated dark console and a live countdown. Free Focus sessions include 15-, 25-, 45-, 60-, and 90-minute choices. Selecting a scheduled task uses that task's saved time window instead. The timer keeps running as you move around the app.

On Windows, you can add executable paths to the restricted-app list. During an active Focus period, FOCUS FLOW checks for those selected executables and attempts to close matching processes. It does not act on every application on the computer. Important dates and calendar events do not activate restrictions.

Process control is reactive: a selected app may appear briefly before the monitor detects it. Closing elevated applications can require the Windows administrator prompt. Protected system processes remain excluded. This behavior is intended as a focus aid, not as a pre-launch security control.

### Home, Insights, and sharing

**Home** brings the day's schedule and progress together. The horizontal Daily timeline shows task titles and descriptions, the time scale, rest gaps, and the active task. A full-year activity map uses five intensity levels to show saved Focus time across the calendar year.

**Insights** shows a seven-day Focus line chart, task completion balance, today's planned Focus/rest split, recent sessions, and saved totals. On supported Windows systems, the local usage tracker also summarizes foreground time by application. It records app identity and elapsed time, not window titles, web addresses, or screen contents. FOCUS FLOW excludes its own dashboard from the usage totals.

**Share** creates an image card locally. The card includes the annual activity map, completed-task count, total Focus time in minutes, and a weekly Focus line chart. You can preview and save the card as a PNG.

### Calendar and important dates

The calendar displays the month as a grid of days. Select a date to add or review an event, then return to today whenever you need to. Events are kept separate from the day plan and never start app restrictions.

### Alarms and notifications

A gentle task-start alarm can play 30 seconds before a scheduled task begins. It is for task starts, not rest periods. Settings includes selectable alarm sounds and a reminder lead time from 5 to 15 minutes.

The Notifications page brings in-app reminders together with saved day-plan notices and task-start alarm history. Each row shows its message and local time, without a date, and can be deleted individually.

## Make the workspace yours

Settings is organized into four pages:

| Page | What is there |
| --- | --- |
| **Task Settings** | Task-start alarm sound and task reminder lead time |
| **Data** | Privacy information, data location, database backup, and Focus-history deletion |
| **Theme** | Simple or wallpaper style, text mode, accent color, and wallpaper selection |
| **Share** | The annual activity-card preview and save action |

The interface offers dark and light text modes and seven accent colors: orange, green, red, blue, yellow, galaxy-inspired purple, and soft pink. Focus keeps its established black-and-orange look; rest and waiting states use blue.

Wallpaper choices include the copper-colored default and a dark Midnight option. You can upload PNG, JPEG, or WebP images up to 8 MiB. The five most recently added custom wallpapers are kept in a gallery, where each image can be selected or removed on its own.

The visual system uses the locally bundled Playfair Display, DM Sans, IBM Plex Mono, and Tajawal fonts. The interface is English-first, with Tajawal available locally for Persian and Arabic glyphs. The app includes ten original SVG icons and credits **powered by NEXODEV**.

## Your data stays on your device

FOCUS FLOW runs a FastAPI service on your computer and stores application records in SQLite. By default, Windows data lives under:

```text
%LOCALAPPDATA%\NEXODEV\FOCUS FLOW\
```

Backups are saved in that user-data folder. The app also supports `FOCUS_FLOW_DATA` when you want to choose another data directory. Wallpaper images are stored as local files rather than inside the application database.

The local service binds to loopback by default. The interface does not require Node.js or an internet connection after the Python dependencies have been installed. Badge images in this README are served by Shields.io when GitHub displays the page.

## Run on Windows

1. Install Python **3.9–3.13** and make sure the Python launcher is available on `PATH`.
2. Extract the project folder.
3. Double-click `run.bat`.
4. Approve the Windows administrator prompt. It is needed for the selected-app process monitor to close apps that run with elevated permissions.
5. Wait for setup to finish. The launcher creates a virtual environment, installs the Python dependencies, initializes the local database, and opens the app at `http://127.0.0.1:8765`.

If you decline the administrator prompt, the launcher exits. FOCUS FLOW's app-restriction feature is Windows-specific; the rest of the local dashboard can be explored on other systems, but process enforcement and foreground-app tracking are inert there.

## Run from source

Create a virtual environment and install the backend dependencies:

```bash
python -m venv .venv

# Windows PowerShell
.venv\Scripts\python.exe -m pip install -r backend/requirements.txt

# macOS / Linux
.venv/bin/python -m pip install -r backend/requirements.txt
```

Start the local server:

```bash
# Windows
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765

# macOS / Linux
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765
```

Then open [http://127.0.0.1:8765](http://127.0.0.1:8765). The frontend is plain HTML, CSS, and JavaScript. It does not need a separate Node build step.

## Run the tests

The project uses Python's built-in `unittest` runner:

```bash
python -m unittest discover -s tests -v
```

The current suite covers day-plan timing, Focus enforcement boundaries, task durations, reminder and alarm behavior, wallpaper validation and gallery management, notification deletion, local storage, and usage tracking. The latest development check completed **42 tests successfully**.

## Inside the project

```text
focusflow/
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI routes and SQLite-backed settings
│   │   ├── day_planner.py      # Day-plan timing and phase transitions
│   │   ├── focus_enforcer.py   # Selected executable-path monitoring
│   │   ├── usage_tracker.py    # Local Windows foreground-app sampling
│   │   └── backup.py           # Local database backup support
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   └── assets/
│       ├── app.js
│       ├── style.css
│       ├── alarms/
│       ├── backgrounds/
│       ├── fonts/
│       └── icons/
├── tests/
├── run.bat
├── architecture.md
└── requirements.md
```

### Main components

- **FastAPI** serves the local web interface and its API.
- **SQLite** stores tasks, dates, Focus sessions, notifications, settings, and app-usage summaries.
- **Vanilla JavaScript** updates the interface and communicates with the local API.
- **Windows process monitoring** uses `psutil` and is limited to the executable paths the user selected.

## Requirements

| Component | Target |
| --- | --- |
| Operating system | Windows 10/11 for process restrictions and app-usage tracking |
| Python | 3.9–3.13 target in the launcher |
| Database | SQLite, initialized locally on first run |
| Browser | A modern browser opened by the local launcher |
| Node.js | Not required to run the app |

The Python versions shown are the project's declared launcher target. Windows process behavior, foreground sampling, and administrator permissions should be verified on an actual Windows device.

## Current scope

FOCUS FLOW is a local Windows desktop companion. It does not include a mobile APK, browser extension, website blocking, or a pre-launch operating-system lock. App restrictions apply to selected `.exe` paths and are enforced while the app's Focus rules are active.

## Project links

<div align="center">

[![Visit mahantec on GitHub](https://img.shields.io/badge/Visit%20GitHub-mahantec-181717?style=for-the-badge&logo=github)](https://github.com/mahantec)
[![Browse GitHub repositories](https://img.shields.io/badge/Browse-GitHub%20repositories-4C8EDA?style=for-the-badge&logo=github)](https://github.com/mahantec)
[![Read the setup guide](https://img.shields.io/badge/Read-Setup%20guide-6A55C2?style=for-the-badge&logo=markdown)](#run-on-windows)
[![Review the architecture](https://img.shields.io/badge/Review-Architecture-27864B?style=for-the-badge)](architecture.md)

<br>

**FOCUS FLOW**  ·  **powered by NEXODEV**

</div>
