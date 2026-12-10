# Active Task

**No implementation task in progress.** The four December developer notes were implemented and passed automated checks. The Files tab is in `ui/files_view.py` with transfers in `management/files.py`. Command streaming is wired through `monitoring/service.py` to `ui/management_view.py`.

- **Standing rules:** tests against `server`/`tvpc` stay read-only (owner decision 2026-11-28). Developer desktop has slow internet: never put a timeout on pip there. Tray-icon note in `stash@{0}` (now implemented as ALRT-07; the owner may drop the stash). No `gnome-screenshot`, no GUI launches or screenshots there unless asked.

## Exact next action

Manual verification can start by opening the Files tab for `server` and `tvpc` and checking directory listings. Upload or download test files only as authorized. Open inbox decisions are Q-01 and Q-10.
