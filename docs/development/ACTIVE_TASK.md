# Active Task

**No task in progress.** PHASE-01 / M-1 completed 2026-11-28 (see DEVELOPMENT_LOG).

- **Developer desktop state:** `~/Documents/ssh-panel` on main with `.venv`; the owner's local tray-icon note is kept in `git stash` (`stash@{0}`), already recorded on main as N-004. `libxcb-cursor0` and `python3.12-venv` installed.
- **Unverified:** the window opened on X11 but a quick grab looked plain dark grey; that the machine list and text render on the real display was not confirmed by eye.
- **Harmless warning seen:** `qt.qpa.services: Failed to register with host portal ... Could not register app ID` (likely because no `.desktop` file is installed for `setDesktopFileName("ssh-panel")`; revisit in PKG-01).

## Exact next action

PHASE-02: worker thread + `MonitorService` (TD-015), MON-01 local collector with shared `/proc` parsers (RES-02), MON-02 SSH collector, MON-03 dashboard.
