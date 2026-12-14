# FOCUS FLOW Architecture

## Runtime and design

FOCUS FLOW remains a local-first Windows desktop companion: a Python FastAPI service on loopback, SQLite in the current user's profile, and a vanilla JavaScript/HTML/CSS interface. The Windows launcher starts the local service and browser UI; no hosted backend or Node runtime is required. Existing user data remains under `%LOCALAPPDATA%\NEXODEV\FOCUS FLOW` by default.

The interface stays English-only and retains the supplied Playfair Display family, bundled DM Sans and IBM Plex Mono, all ten original SVG assets, the existing dark editorial productivity-console design, and the footer credit `powered by NEXODEV`. Focus remains black/orange; daily rest has a distinct black/blue state.

## Daily plan and local time

Tasks remain in the existing `tasks` table with their local `due_date`, `start_time` and `end_time`. A new `day_plans` record, unique per local calendar date, stores whether that day has been started, the current phase (`waiting`, `focus`, `rest`, `await_continue`, or `completed`), phase boundaries, active/next task and accumulated rest. Notifications created by phase transitions are durable in `day_plan_notifications`. This is an additive schema migration; existing tasks and Focus history are retained.

`backend/app/day_planner.py` owns the daily-plan state machine and runs independently of the page selected in the browser. The API reconciles state on reads and commands, while a small backend worker advances boundaries even if the dashboard is on another section or its browser is closed. Task windows use the computer's local wall clock and its current local timezone; persisted session instants use ISO timestamps with offsets/UTC as appropriate. Task gaps are the planned rest periods. A rest timer ending creates a notification and waits for `Continue the day`; no second Start Day is offered for that date.

Scheduled Focus sessions use the existing `focus_sessions` table and existing app restriction rules. The FocusEnforcer continues to call the existing `terminate_user_processes` function unchanged. Once a date has a started day plan, scheduled-window-only enforcement is gated by the plan phase; only a live Focus phase enforces selected paths, leaving rest unrestricted. Legacy standalone scheduled tasks without a day-plan record retain their prior enforcement behavior.

## Local app usage

`backend/app/usage_tracker.py` samples the foreground Windows process and aggregates seconds by local date and executable name in `app_usage_daily`. It stores no window title, URL, or content; the FOCUS FLOW browser window title is inspected transiently only to exclude the app's own dashboard and is never persisted. Long sampling gaps (such as sleep/resume) are discarded rather than backfilled. Collection is inert on non-Windows systems, where the Home card reports that Windows is required.

## UI and analytics

The Home page combines a current-year daily Focus heatmap (five orange activity levels), today's task/rest timeline, live Focus/rest totals, a cross-page day-phase timer and a per-application foreground-time breakdown. Activity values come from saved Focus session records; app usage comes from the local Windows foreground sampler. Task entry remains optional for a full day, and one scheduled task is enough to start a day plan.

## Verification boundary

Unit and API tests run on the sandbox using temporary SQLite databases and injected clocks/providers. Real Windows foreground-window sampling, native process termination, UAC behavior, OS notification delivery and sleep/time-change behavior require verification on Windows 10/11; sandbox success is not represented as Windows certification.