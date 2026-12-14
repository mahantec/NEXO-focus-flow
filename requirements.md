# FOCUS FLOW Product Requirements

## Daily planning and execution

- The Tasks page supports a local-date schedule made from task title, description, start time and end time. A complete day is optional; one scheduled task is a valid plan.
- `Start Day` starts a date's plan only once. It is not shown again after the plan has started, including after a restart or page navigation.
- During each scheduled task, the Focus timer counts down to that task's scheduled end and selected Windows executable paths are restricted. At the scheduled end the task is completed automatically.
- Time gaps between task windows are rest periods. App restrictions are off during rest. The rest timer is independent of the active UI section; when it expires, the user receives a notification and can select `Continue the day` to begin the next task. A 35-minute gap produces a 35-minute rest; this is derived from the schedule, not a universal fixed break.
- If the user starts a plan after a task has begun but before it ends, Focus starts with the remaining scheduled time and the UI/notification says `Time is running out`. Task timers and plan state are based on the Windows machine's local clock and remain authoritative across navigation and refresh.
- Once a day plan is started, its task schedule is protected from edits/deletion that could invalidate active phase boundaries. Existing manual/free Focus remains available outside a running day plan.

## Home dashboard

- Show a complete calendar-year activity heatmap, with each cell representing one local calendar day and five increasing orange intensity levels based on saved Focus time.
- Show today's schedule as a readable time-ordered timeline with each task's time, title and description, plus the rest gaps.
- Show today's total Focus time and rest time, including live elapsed values while applicable.
- Show the duration and share of each foreground Windows application used today. Record executable identity and elapsed foreground time locally; do not persist window titles, visited URLs or window content. The app's own dashboard is not counted as another app.

## Visual, accessibility and data constraints

- The product interface remains English-only. Retain the supplied Playfair Display font, complementary local fonts, ten original SVG assets and `powered by NEXODEV` footer.
- Focus mode keeps its black/orange visual system; the rest panel uses black/blue. Timers must continue while the user changes application sections; respect reduced-motion preferences and responsive layouts.
- Keep all task, Focus, day-plan and app-usage records local by default. Add schema migrations without deleting or rewriting existing records.
- Preserve the existing exact-path process-termination behavior, protected-process exclusions, and user emergency unlock. Do not alter `terminate_user_processes`; only connect new day-plan phases to when existing restrictions are active.
- Events do not activate app restrictions. Website extensions/website blocking and alarms are not part of this release.

## Verification

- Test schedule validation, one-task plans, unique Start Day, late starts, automatic task completion, rest timing/Continue, local-time boundaries, year totals, local usage aggregation and legacy enforcement behavior with unit tests.
- Windows-only behavior must be labeled as not fully certified until verified on an actual Windows device.