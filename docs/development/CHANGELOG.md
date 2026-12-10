# Changelog

User-oriented record of meaningful changes. Organized by milestone/version once releases exist.

## 0.1.3 — 2026-12-10

- Commands uses one Run action. Each custom or saved command opens an interactive terminal tab inside the Commands pane, where its output and exit status remain available after it finishes.

## 0.1.2 — 2026-12-10

- Files now shows local and remote directories side by side. Drag files across, double-click a file to copy it to the other pane, or use **..** to go up. The transfer queue shows each file's status and supports pausing and removing waiting files.

## 0.1.1 — 2026-12-10

### Changed

- Commands show stdout and stderr as output arrives.
- A single click on an Overview card opens that machine's tab.

### Added

- History includes 15-minute and 30-minute ranges.
- The Files tab on remote machines browses directories and transfers individual files over SFTP.

## 0.1.0 — 2026-11-28

### Added

- 2026-11-28: Installer: `scripts/install.sh` adds a menu entry, the `ssh-panel` and `ssh-panel-update` commands; Help → Update ssh-panel and Help → About. Version 0.1.0.
- 2026-11-28: Alerts: desktop notifications when CPU stays high, memory or a disk is nearly full, or a machine goes offline (and when it recovers); thresholds in Settings. A tray icon keeps monitoring running when the window is closed.
- 2026-11-28: Management: end a process from the Processes tab; Services, Logs and Commands tabs per machine. Actions run as your SSH user; anything that needs root opens `sudo …` in a terminal where you type the password yourself.
- 2026-11-28: Check connection (step by step), reorder or hide dashboard cards, and export/import a backup of machines and settings.
- 2026-11-28: License: GPL-3.0.
- 2026-11-28: History: every machine's CPU, memory, network and disk usage is saved locally (SQLite) while the app runs; a History tab shows graphs for the last hour up to the last year. Offline machines show their last known values.
- 2026-11-28: Terminals: a Terminals tab with an embedded terminal per machine (your shell locally, `ssh` for remote machines), tabs, split view, copy/paste and reconnect; or open a machine in your own terminal app.
- 2026-11-28: Settings (Ctrl+,): poll interval (default 2 s), how long history is kept, and which external terminal to use.
- 2026-11-28: Live monitoring: overview dashboard of all machines, a tab per machine with system info, CPU (per core), memory, swap, load, uptime, storage, network and a sortable process list; add/edit/remove machines; host-key review and passphrase prompts; SSH setup guide.
- 2026-11-28: The app starts (`ssh-panel`) with a dark window listing the machines in `~/.config/ssh-panel/machines.json`. No monitoring yet.
- 2026-11-28: SSH connection core (not yet visible in the UI): key/agent/passphrase auth, host-key verification, automatic reconnection.
- 2026-11-28: Project documentation, requirements, and roadmap. No application functionality exists yet.
