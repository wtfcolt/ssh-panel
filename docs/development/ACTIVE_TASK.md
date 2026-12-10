# Active Task

**No implementation task in progress.** The four December developer notes were implemented and passed automated checks. The Files tab is in `ui/files_view.py` with transfers in `management/files.py`. Command streaming is wired through `monitoring/service.py` to `ui/management_view.py`.

PHASE-07 / M-7 packaging completed 2026-11-28. The owner verified the installed menu entry and updater on the developer desktop.

- **Standing rules:** tests on `server`/`tvpc` read-only; never put a timeout on pip on the desktop (slow internet); tray note still in `stash@{0}` (feature implemented as ALRT-07, safe to drop when the owner agrees); no GUI launches or screenshots on the desktop unless asked.
- **Desktop state:** checkout at main, ssh-panel 0.1.0 installed for the user in `~/.local/share/ssh-panel/venv`.

## Exact next action

Manual verification can start by opening the Files tab for `server` and `tvpc` and checking directory listings. Upload or download test files only as authorized. Open inbox decisions are Q-01 and Q-10.
