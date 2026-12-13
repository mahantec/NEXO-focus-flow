# FOCUS FLOW — delivery outcomes

## 1. Local Windows runtime and launcher — open
- Deliver one primary launcher. On execution it checks Python/runtime and required dependencies, installs missing Python packages and frontend dependencies, creates required directories, initializes the database, applies migrations, starts backend/frontend/local components, opens the default browser and detects existing instances to prevent duplicate launches.
- Show clear errors when a required runtime/dependency cannot be installed; users should not need to install individual libraries manually.
- Implement graceful shutdown and cleanup; prevent duplicate background processes; handle unexpected shutdowns and database errors without silently discarding data.
- Verify and document a concrete supported Python version range rather than claiming unspecified compatibility. Do not require administrator privileges unnecessarily.

## 2. Local API, relational database and persistence — open
- Run the core application locally and do not require an external server for core functionality.
- Use Python + FastAPI, SQLite, data validation and versioned migrations. Separate normalized structures for tasks, recurring schedules/occurrences, task evaluations, important dates/reminders, focus sessions/profiles, notifications, website statistics, blocking rules and application settings.
- Persist user data across application restarts; provide backup/restore and never automatically delete historical task records or silently discard user data.
- Validate inputs and secure local application communication; retain user data locally by default and collect no unnecessary personal information.

## 3. English interface, supplied font, themes and assets — open
- Keep the entire application interface in English. Deliver a premium, modern, professional productivity product with clean hierarchy, consistent spacing, accessible controls, responsive layouts and smooth but restrained animations.
- Inspect and integrate the supplied Playfair Display font and use it as the primary display typography. Use locally bundled DM Sans and IBM Plex Mono as complementary UI/numeric fonts with explicit weight/style mappings across the main app and extensions.
- Provide dark, light, midnight, AMOLED and additional modern themes. Switching is immediate and persistent, with custom accent/palette controls and preview; apply coherent semantic colors to dashboards, task manager, calendar, focus mode, dialogs, forms, menus, notifications, charts and extension interfaces.
- Deliver exactly ten purposeful English-labeled original SVG assets for the brand, focus, tasks, calendar, analytics, blockers, notifications, important dates, breaks and settings. Include “powered by NEXODEV” below the assets/in the app footer.
- Support dashboard widgets that can be shown/hidden, rearranged and saved in custom layouts.

## 4. Setup wizard and editable preferences — open
- On first launch, show an onboarding flow with Welcome, General Preferences, Applications to Block, Browser Websites to Block, Allowed Websites, Focus Preferences, Notification Preferences, Timer Preferences, Review Settings and Setup Complete.
- Make advanced options optional, permit skipping optional steps, avoid overwhelming the user, save preferences locally, allow changes later and navigate to the main dashboard after onboarding.
- Detect installed Windows applications and show a searchable selectable list, permit manual application additions and let users configure blocking modes.
- Permit blocked and allowed website entry by domain or URL and support custom website categories.

## 5. Tasks, evaluation, history and time tracking — open
- The task title is the only required field. Optional fields include description, date, start/end time, priority, category, tags, estimated/actual duration, attachments, status and reminders.
- After completion, offer an optional quality review with overall score, work quality, result satisfaction, completion quality, notes, what went well and what could improve; permit skipping evaluation.
- Support task timer start, pause, resume and stop; record actual working time and break time and compare estimated versus actual duration.
- Support daily, weekly, monthly, yearly and custom recurrence, recurrence end date or unlimited schedules, skipping/editing individual occurrences, editing an entire series, pausing recurrence schedules and independent occurrence completion/evaluations.
- Preserve completed-task history and never automatically delete historical records.

## 6. My Dates and unified calendar — open
- Provide a dedicated My Dates section for birthdays, anniversaries, exams, interviews, travel dates, personal events, project deadlines and other important dates.
- Support annual recurrence, custom and multiple reminders, days-remaining counter, notes/descriptions and calendar integration; visually distinguish important dates from ordinary tasks.
- Calendar supports day/week/month views, upcoming events, scheduled/recurring tasks, important dates and reminders, with distinct indicators, filters, navigation and quick access to details.

## 7. Focus Mode and profiles — open
- Provide task focus and free focus sessions, Pomodoro/custom timers, short and long breaks, focus history/statistics, distraction tracking, session notes, pause/resume and emergency unlock.
- Permit custom focus profiles (for example studying, programming, reading and personal work) with blocked applications, website rules, allowed sites, timer and notification preferences.
- Synchronize session/profile state with installed extensions when available; the main app continues working when extensions are absent.

## 8. Safe Windows application blocking — open
- Let users select/search installed applications, configure soft/hard restriction modes, multiple applications and custom blocking profiles; activate restrictions during focus sessions, show remaining time, record history and restore access after sessions end.
- Never lock the entire OS, interfere with essential Windows/security/recovery/emergency processes, require unnecessary administrator rights, or remove the user's reliable recovery path. Always provide user-controlled emergency unlock.

## 9. Chrome and Firefox WebExtensions / Website Lock — open
- Deliver two independently installable extensions, for Chrome and Mozilla Firefox, sharing code where possible and handling browser compatibility differences. Include separate installation instructions and no manual API address/port configuration.
- Connect to the running local app using a secure authenticated localhost API or Native Messaging; detect and reconnect automatically, synchronize focus sessions/rules, monitor connection status and persist configuration across app/browser restarts.
- Implement navigation-level domain/subdomain blocking across relevant tabs, not merely tab closing; support blocklists, allowlists, categories, profiles, scheduled rules, temporary unlock and blocked-attempt history.
- Recover from application or browser restarts. The main application must continue working without either extension.

## 10. Website usage and optional productivity estimate — open
- Track active-tab time by site, active browser window, daily/weekly/monthly usage, most visited sites, productive/distracting categories, trends and comparisons.
- Do not count background tabs or inactive periods as active browsing. Allow pausing/disabling tracking, deleting stored stats and excluding sites. Store locally by default.
- Productivity estimate is optional and clearly described as imperfect; do not present website categories/time as objective personal-performance measurements.

## 11. Notifications and violation history — open
- Unified notification center supports task start/end reminders, upcoming events, birthdays, focus completion, breaks, website/application warnings, rule violations and daily summaries.
- Violation event flow detects an attempted restricted app/site, records the event and timestamp, explains the responsible rule, shows an appropriate notification and includes it in violation history.
- Support desktop and sound notifications, customizable sounds, snooze, history and per-category preferences. Suppress repeated identical notifications.

## 12. Dashboard and actual-record analytics — open
- Dashboard displays today's tasks, upcoming important dates, active focus session, total focus time, task completion statistics, overdue tasks, weekly productivity overview, website usage summary, application-blocking status and recent notifications.
- Analytics includes daily/weekly/monthly statistics, task completion rates, focus statistics/time, estimated-versus-actual work duration, task quality trends, website usage reports, distraction statistics and application-blocking attempts.
- Calculate all statistics from actual stored records; do not use hard-coded sample stats in the functional application. Provide meaningful visualizations and report export where appropriate.

## 13. Settings, privacy and compatibility — open
- Provide editable general, appearance/theme/accent/typography, notifications/sounds, focus, application blocking, website blocking, browser connections, privacy, data management and backup/restore settings.
- Keep core data local by default; provide clear runtime/dependency/browser errors and document Python/browser support only after verifying it.

## 14. Quality and honest handoff — open
- Implement and check modules incrementally. Verify launcher and dependency setup, backend/frontend startup, database migration/persistence, task flows, recurring occurrences, reminders/notifications, focus timer, Windows blocking safety, website navigation blocking, both extension installations/reconnection, theme/font integration, analytics calculations, and restart/recovery before claiming each is complete.
- Do not create superficial UI-only demos, fake buttons or essential TODO placeholders. If a feature cannot be completed, identify the exact limitation rather than presenting a fake implementation.
- Final handoff describes implemented features, project structure, technologies, installation/execution, extension installation, Python/browser compatibility and known limitations.


## Current implementation update (December 2026)
- [x] Independent black/amber Focus console with task selection, countdown timer, pause/resume/finish and emergency unlock visibility.
- [x] Windows restriction status distinguishes unsupported, off, armed/waiting, no selected executables and active enforcement.
- [x] Fixed free-focus enforcement: any running Focus session now activates selected executable-path checks without requiring a linked task; process polling runs at 0.75-second intervals; a detected launch is closed where Windows permissions allow and redirects the default browser to the Focus Mode page (four-second throttle).
- [x] Added the missing `psutil` dependency used by the Windows process worker, logs worker failures, and made `run.bat` request Administrator approval as requested; declined UAC exits without starting the app.
- [x] Local seven-day focus chart, task-completion ring and recent session list backed by SQLite analytics/history APIs.
- [x] Set the footer credit to “powered by NEXODEV”.
- [ ] Verify exact-path process termination, UAC elevation, and live status behavior on Windows 10/11; sandbox is non-Windows.
- [x] Task dialog Cancel/close bypasses required-title validation; Save still requires a nonblank title. Event dialog and Focus UI are unchanged.
- [x] Selected Windows app paths auto-arm when enforcement has never been configured, and restrictions run during an open task's scheduled local time window. Explicit Emergency unlock remains respected; important dates/events do not trigger restrictions.
- [x] Confirmed the app safeguards list already provides a remove control for each selected application.
- [x] Starting a timed task uses its exact end-minus-start duration for the Focus timer; unscheduled tasks retain the 25-minute default.
- [x] Default SQLite storage and backups are in the current user's profile, with a non-destructive first-run copy from the old program-folder database.
- [x] Settings can delete completed Focus history while keeping running/paused sessions and all tasks, dates and app rules.
