# Active Task

**PHASE-05 management and PHASE-06 alerts: implemented, verification pending** (owner: "lets queue both phases up"; plan approved on a decision card 2026-11-28).

- **Done:** code on main (commits 4397aa5 Phase 5, 6d5826d Phase 6, 2374864); 117 tests pass, 4 skipped in the cloud; headless screenshots of Services, Logs, Commands, the overview with alerts, Settings and the connection check.
- **Not yet verified:** RES-06 read-only check of `systemctl`/`journalctl` output on localhost, `server`, `tvpc` (sent to the desktop session; paused on the owner's plan limit until 05:00 UTC); the test suite on the desktop; `SSH_PANEL_TEST_HOST=server|tvpc pytest -m sshd -s` (now includes a read-only services/logs/diagnostics test); the tray icon and notifications on Cinnamon; the owner's look at the app.
- **Owner decision 2026-11-28:** keep `server`/`tvpc` read-only ("No, keep it read-only" on a card offering a throwaway `sleep` kill test). Ending processes is tested on localhost only. Never start/stop/restart/kill anything on `server` or `tvpc` in tests.
- **Files:** `src/ssh_panel/management/`, `src/ssh_panel/alerts/engine.py`, `src/ssh_panel/connections/diagnostics.py`, `src/ssh_panel/config/backup.py`, `src/ssh_panel/ui/{management_view,tray,diagnostics_dialog}.py`, plus changes in `machine_view.py`, `main_window.py`, `dashboard.py`, `settings_dialog.py`, `monitoring/service.py` (`run_script`).
- **Developer desktop:** slow internet, never put a timeout on pip there. Tray-icon note in `stash@{0}`. No `gnome-screenshot`, no GUI launches or screenshots unless asked.

## Exact next action

Owner opens the app and checks the new tabs, alerts, tray and Check connection. On success mark MGMT-01..04, ALRT-01..07, M-5 and M-6 Completed.

Desktop verification done 2026-11-28: 118 passed, 3 skipped; sshd tests passed on `server` and `tvpc` (read-only); RES-06 written.
