# Active Task

## PHASE-01 Foundation (started 2026-11-28)

- **Completed:** RES-01..04; FND-01 (approved 2026-11-28); FND-02..05. On the developer desktop (Linux Mint 22.3, Python 3.12.3): 36 tests passed, real-sshd test passed against `server` and `tvpc`.
- **Remaining for M-1:** the window did not open on the real X11 display because `libxcb-cursor0` is missing (Qt 6.5+ requirement). Headless it runs. After `sudo apt install libxcb-cursor0`, confirm `.venv/bin/ssh-panel` opens.
- **Developer desktop state:** `~/Documents/ssh-panel` on main, `.venv` created; the owner's local tray-icon note is kept in `git stash` (`stash@{0}`), already recorded on main as N-004.

## Exact next action

1. Window check above; then mark M-1 Completed.
2. PHASE-02: worker thread + `MonitorService` (TD-015), MON-01 local collector with shared `/proc` parsers (RES-02), MON-02 SSH collector, MON-03 dashboard.
