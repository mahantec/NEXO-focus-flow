# FOCUS FLOW Product Requirements

## Daily planning and execution

- The Tasks page supports a local-date schedule made from task title, description, start time and end time. A complete day is optional; one scheduled task is a valid plan.
- `Start Day` starts a date's plan only once. It is not shown again after the plan has started, including after a restart or page navigation.
- During each scheduled task, the Focus timer counts down to that task's scheduled end and selected Windows executable paths are restricted. At the scheduled end the task is completed automatically.
- Time gaps between task windows are rest periods. App restrictions are off during rest. The rest timer is independent of the active UI section; when it expires, the user receives a notification and can select `Continue the day` to begin the next task. A 35-minute gap produces a 35-minute rest; this is derived from the schedule, not a universal fixed break.
- If the user starts a plan after a task has begun but before it ends, Focus starts with the remaining scheduled time and the UI/notification says `Time is running out`. Task timers and plan state are based on the Windows machine's local clock and remain authoritative across navigation and refresh.
- Once a day plan is started, its task schedule is protected from edits/deletion that could invalidate active phase boundaries. Existing manual/free Focus remains available outside a running day plan.

## Home dashboard

- Show a complete calendar-year activity heatmap, with each cell representing one local calendar day and five increasing intensity levels based on saved Focus time; the five shades follow the user's selected accent color.
- Show today's schedule as a readable time-ordered timeline with each task's time, title and description, plus the rest gaps.
- Show today's total Focus time and rest time, including live elapsed values while applicable.
- Show the duration and share of each foreground Windows application used today. Record executable identity and elapsed foreground time locally; do not persist window titles, visited URLs or window content. The app's own dashboard is not counted as another app.

## Settings and appearance

- Settings is divided into separate Task Settings, Data, Theme and Share pages. Opening Settings defaults to Task Settings. Task Settings retains Task start alarm and Task reminders; Data contains Privacy & data, database backup, and Focus-history deletion; Share retains the annual activity-card action.
- Appearance preferences are saved locally and restored on startup. The Theme page offers Simple and Wallpaper styles, a Dark/Light mode, and Orange (default), Green, Red, Blue, Yellow, galaxy-inspired Purple and soft Pink accents.
- Simple style uses the selected Dark/Light mode for the app's base background and text. Wallpaper style uses the selected wallpaper (or the existing bundled background until one is supplied); Dark/Light changes text contrast without changing the established blur strength, blur tint, panel opacity or blur layering.
- User wallpapers are limited to PNG, JPEG or WebP images up to 8 MiB, validated and stored in the per-user data directory rather than the application folder or the SQLite database. Keep at most the five most recently uploaded custom wallpapers; selecting or deleting one must not discard other retained images. Offer the bundled copper wallpaper by default and a bundled black Midnight wallpaper, alongside local uploads. Deleting a wallpaper must not affect other local records.
- The Notifications page presents each saved notification as a readable row with its local time only (no date) and an individual delete action; deletion is scoped to the notification's source kind and identifier.
- The selected accent coordinates primary buttons, charts, the full-width annual heatmap, Share-card charts and general Focus accents; the established orange Focus console visuals remain unchanged by the added accent choices. Rest mode and the waiting-for-task state remain blue; buttons and general accent-bound charts still follow the chosen accent. Keep exactly ten original SVG assets and recolor existing assets with CSS filters or equivalent styling.

## Visual, accessibility and data constraints

- The product interface remains English-only. Retain the supplied Playfair Display font, complementary local fonts, use locally bundled Tajawal for Persian/Arabic glyphs, exactly ten original SVG assets and `powered by NEXODEV` footer.
- Focus mode keeps its black visual system with an accent color selected by the user; the rest panel and waiting-for-task state remain black/blue. Timers must continue while the user changes application sections; respect reduced-motion preferences and responsive layouts.
- Keep all task, Focus, day-plan, app-usage and appearance records local by default. Add schema migrations without deleting or rewriting existing records.
- Preserve the existing exact-path process-termination behavior: only selected `.exe` applications in the restricted list are closed, with the existing protected-process exclusions and user emergency unlock. Do not alter `terminate_user_processes`; only connect new day-plan phases to when existing restrictions are active.
- Events do not activate app restrictions. The existing task-start alarm and reminder behavior remains unchanged by the Settings reorganization; website extensions/website blocking are not part of this release.

## Verification

- Test schedule validation, one-task plans, unique Start Day, late starts, automatic task completion, rest timing/Continue, local-time boundaries, year totals, local usage aggregation and legacy enforcement behavior with unit tests.
- Test appearance preference persistence and validation, wallpaper type/size/signature checks, five-item gallery retention/migration/selection/deletion, and isolation from other local records. Test notification deletion by kind and identifier.
- Windows-only behavior must be labeled as not fully certified until verified on an actual Windows device.
