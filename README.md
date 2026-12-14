 <div align="center">

# 🚀 FocusFlow

### Make room for what matters.

**A personal productivity, task management, and focus application.**

<p>
  <a href="https://github.com/mahantec">
    <img src="https://img.shields.io/badge/GitHub-mahantec-181717?style=for-the-badge&logo=github" alt="GitHub">
</p>

</div>

---

## 📌 About the Project

**FocusFlow** is a personal productivity and task management application inspired by modern productivity tools like Microsoft To Do. It is designed to provide a simple yet powerful workspace where users can organize their daily responsibilities, plan upcoming events, manage their schedules, and monitor their productivity.

The main goal of FocusFlow is to bring everyday task management and focus tools together in one centralized environment, making it easier to stay organized without dealing with complicated workflows.

With its modern interface, carefully structured dashboard, and practical productivity features, FocusFlow helps users turn their plans into manageable tasks and maintain a better overview of their daily activities.

Whether you are managing personal responsibilities, studying, working on projects, or planning your schedule, FocusFlow provides a dedicated space to keep everything organized.

## ✨ Features

### 📋 Task Management
- Create, edit, and organize tasks.
- Set task dates and schedules.
- Manage task deadlines and priorities.
- Keep track of completed and pending tasks.
- Organize responsibilities in a centralized workspace.

### 🎯 Focus Mode
- Dedicated focus environment.
- Built-in focus timer.
- Track time spent on focus sessions.
- Automatically close user-selected applications when starting a focus session.
- Reduce digital distractions and maintain concentration.

### 📅 Calendar & Planning
- View and manage scheduled tasks.
- Keep track of upcoming activities.
- Organize your schedule by date.
- Maintain a clearer overview of your plans.

### ⭐ Personal Dates
- Save important personal dates.
- Keep track of birthdays, exams, and special occasions.
- Manage events separately from regular tasks.

### 📊 Productivity Insights
- Track completed tasks.
- Monitor total focus time.
- View overdue tasks.
- Get a visual overview of your productivity and task completion.

### 🔔 Notifications
- Stay informed about upcoming activities.
- Keep track of important reminders.
- Manage task-related notifications.

### 🌐 App & Web Blocks
- Manage digital distractions.
- Select applications to be closed during focus sessions.
- Support a more focused working environment.

## 🎨 User Interface

FocusFlow features a modern, dark-themed interface with a minimal design philosophy. Its visual structure is designed to keep important information accessible while avoiding unnecessary complexity.

The dashboard brings together:
- Daily task overview.
- Focus session controls.
- Productivity statistics.
- Task completion progress.
- Quick access to the main application sections.

## 🛠️ Built With

- **Python** – Application logic and functionality.
- **HTML** – User interface and application layout.
- **Batch Script** – Windows execution and startup workflows.

## 🎯 Project Philosophy

FocusFlow is built around a simple idea:

**You don't need to do everything at once. You just need to make progress on what matters.**

The application aims to make productivity more accessible by combining planning, task organization, and focus management in one workspace.

---

## 👨‍💻 Developer

**Developed by Mahan Banaii**

- GitHub: [@mahantec](https://github.com/mahantec)

---

<div align="center">

**FocusFlow — Make room for what matters.**

</div>

This is an initial functional slice, not completion of the entire supplied specification. The bundled app currently provides task CRUD/status, date add/remove, focus start/pause/resume/finish, theme preference persistence, a SQLite backup endpoint and analytics derived from saved tasks/sessions. Starting a task uses the exact difference between its saved start and end times when both are present; otherwise, its required Estimate supplies the Focus duration. Selecting a task in Focus mode automatically sets that duration and hides the session-length control; Free focus keeps editable duration presets. Settings can delete completed Focus session history while preserving running/paused sessions and all tasks, dates and app paths. User records and backups live in the per-user data directory, separate from the program folder; the Settings page displays the path. Browser extension and website blocking are not included. Windows app restriction requires Windows, selected .exe paths and an active scheduled task or any running focus session. Selecting the first executable arms restrictions by default on Windows; a previously saved Emergency unlock remains respected. Scheduled tasks activate restrictions only during their saved local date/start/end window; important dates/events do not trigger app restrictions. The worker uses `psutil` (included in the requirements) to check selected paths every 0.75 seconds; when it detects a selected process, it tries to terminate it and opens the Focus Mode page in the default browser (throttled to one redirect per four seconds). The app is user-mode and reactive, not a pre-launch block, so the selected app may appear briefly. The Windows UAC prompt is necessary for terminating processes running elevated; protected/system processes remain excluded. Enforcement is inert on non-Windows hosts and still needs real-device verification. Set `FOCUS_FLOW_FOCUS_URL` if the app is served from a non-default local URL. Status reporting distinguishes armed, waiting, active, unsupported and missing-app states. The Focus session itself does not need to be linked to a task to trigger selected-app limiting. Alarms are intentionally removed. Desktop notifications, recurrence, quality evaluations, onboarding wizard, data restore flow and a robust managed shutdown/installer lifecycle are not yet delivered. These must be implemented and verified before they are represented as available.

The launcher declares Python 3.9–3.13 as its initial target. That is a stated support target, not yet a cross-version QA result; verify it on each target interpreter before calling it certified. The database uses SQLite and applies backward-compatible column additions at application startup.
