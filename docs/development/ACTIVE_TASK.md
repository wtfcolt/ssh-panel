# Active Task

**PHASE-03 history and PHASE-04 terminal: implemented, verification pending** (owner: "go ahead with phase 3 and phase 4").

- **Done:** code on main (commits fd15659 terminal, e5e8ecf history); 75 tests pass, 2 skipped in the cloud; headless screenshots of the Terminals and History tabs checked.
- **Not yet verified:** the test suite on the developer desktop (needs `pip install -e '.[dev]'` again: PySide6 is now pinned to 6.11.2 for pyside6-qtermwidget); `SSH_PANEL_TEST_HOST=server` and `=tvpc` with `pytest -m sshd` (includes an embedded SSH terminal session); the owner's look at the Terminals and History tabs.
- **Files:** `src/ssh_panel/terminal/`, `src/ssh_panel/history/store.py`, `src/ssh_panel/ui/{chart,history_view,settings_dialog,terminal_page}.py`, `src/ssh_panel/config/settings.py`.
- **Developer desktop:** owner's tray-icon note kept in `git stash` (`stash@{0}`), recorded on main as N-004. Do not use `gnome-screenshot` there, and do not launch the GUI or take screenshots there unless asked.

## Exact next action

Run the tests on the developer desktop, then ask the owner to open the Terminals and History tabs. On success mark HIST-01..04, TERM-01..04, M-3 and M-4 Completed.
