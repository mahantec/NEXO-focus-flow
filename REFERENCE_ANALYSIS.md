# Focus enforcement: reference analysis and implementation boundary

The user-provided `FocusFlow-PC-main.zip` was inspected as a behavioral reference. Its GPL-2.0 license was retained as a constraint: this project does not include copied source code, bundled graphics, or copied screen layouts. The features below were implemented independently in FOCUS FLOW.

## What the reference does

- `FocusFlow-PC-main/src/main/kotlin/com/focusflow/services/FocusSessionService.kt`: session start enables a session-wide enforcement flag independently of whether a task is attached.
- `FocusFlow-PC-main/src/main/kotlin/com/focusflow/enforcement/ProcessMonitor.kt`: combines a Windows foreground-window event hook with polling as a fallback and a background-process sweep. Matching processes are terminated and attempts are logged.
- The reference is more immediate than a timer-only UI because opening/focusing a blocked process triggers its monitor; polling covers missed event notifications.

## FOCUS FLOW implementation

- Every running Focus session (task-linked or free focus) or active scheduled task can activate selected app restrictions. A free-focus session no longer falls through the task-only gate.
- The local Windows worker checks the selected executable paths every 0.75 seconds, matches full executable paths, and terminates matching user processes where permitted. A detected launch opens the dedicated Focus Mode page in the default browser (throttled to once per four seconds). Critical shell, system, security, recovery and FocusFlow processes remain protected; Emergency Unlock remains available.
- A later inspection found that the worker imported `psutil` on Windows but the installer requirements did not include it; the scheduler swallowed that import failure, so no process could be terminated. `psutil` is now declared and worker exceptions are logged. The Windows launcher also requests UAC elevation, as requested.
- The UI reports platform support, arming, selected-path count and whether a session/scheduled window qualifies, rather than presenting an unsupported host as actively blocking.

## Important difference

FOCUS FLOW currently uses polling, not the reference app's native foreground event hook or a pre-launch Windows policy. The user declined registry-based interception; no IFEO/AppLocker launch rules are added. The worker closes a matching process and then opens the Focus Mode page; this is reactive, so the selected application may appear briefly before it is closed. Exact-path matching also means the user should select the executable that actually remains running; launchers that hand off to a different executable may require selecting that process's `.exe` path as well. Windows termination and UAC behavior must be verified on Windows 10/11; this development environment is non-Windows.
