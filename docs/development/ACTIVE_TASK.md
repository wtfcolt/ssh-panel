# Active Task

## PHASE-02 Monitoring (started 2026-11-28)

- **Done:** MON-01..09 implemented. Files: `src/ssh_panel/monitoring/` (parsers, script, collectors, service, models), `src/ssh_panel/ui/` (dashboard, machine_view, dialogs, widgets, format, state, main_window), `app.py`. Tests: `tests/test_parsers.py`, `tests/test_monitoring.py`, `tests/test_app.py`; the optional `sshd` test now also runs the full SSH collector.
- **Tests:** 57 passed, 1 skipped in the cloud; real-sshd test passed against a local OpenSSH sshd.
- **Verified:** 57 tests and the real-machine collector test pass on the developer desktop against `server` and `tvpc`.
- **Not verified:** the live window on the owner's display (step 2 below).
- **Developer desktop:** owner's tray-icon note kept in `git stash` (`stash@{0}`), recorded on main as N-004. Do not use `gnome-screenshot` there (crashes Cinnamon).

## Exact next action

1. On the developer desktop: `git pull`, `.venv/bin/pip install -e '.[dev]'`, `.venv/bin/pytest -q`, `SSH_PANEL_TEST_HOST=server .venv/bin/pytest -m sshd -s` and `tvpc`.
2. Owner adds `server` and `tvpc` in Machines → Manage machines (Host field = alias) and checks the M-2 criteria: all FR-DASH-03 metrics, one machine unplugged keeps the others updating, automatic reconnect.
3. Then mark MON-01..09 and M-2 Completed.
