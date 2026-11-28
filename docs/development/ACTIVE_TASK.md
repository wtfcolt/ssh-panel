# Active Task

**PHASE-07 packaging: implemented and installed on the developer desktop; owner check pending** (owner: "move on to the next phase"; chose the install script, TD-022).

- **Done:** `scripts/install.sh`, `scripts/uninstall.sh`, menu entry and icon, `ssh-panel-update`, Help → Update/About, version 0.1.0. Installed on the desktop (no Qt download, cached wheels) and updated once with `ssh-panel-update` (15ac6c7..687e878, no downloads). 120 passed, 4 skipped in the cloud; 121 passed, 3 skipped on the desktop.
- **Not yet verified:** the owner opening ssh-panel from the menu (System Tools → ssh-panel) and seeing the icon.
- **Standing rules:** tests on `server`/`tvpc` read-only; no pip timeouts on the desktop; tray note in `stash@{0}`; no GUI launches or screenshots on the desktop unless asked.

## Exact next action

Owner opens ssh-panel from the menu. On success mark PKG-01, PKG-02 and M-7 Completed. After that every roadmap phase is done; remaining open questions are Q-01 and Q-10.
