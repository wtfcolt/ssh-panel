# Changelog

User-oriented record of meaningful changes. Organized by milestone/version once releases exist.

## Unreleased

### Added
- 2026-11-28: History: every machine's CPU, memory, network and disk usage is saved locally (SQLite) while the app runs; a History tab shows graphs for the last hour up to the last year. Offline machines show their last known values.
- 2026-11-28: Terminals: a Terminals tab with an embedded terminal per machine (your shell locally, `ssh` for remote machines), tabs, split view, copy/paste and reconnect; or open a machine in your own terminal app.
- 2026-11-28: Settings (Ctrl+,): poll interval (default 2 s), how long history is kept, and which external terminal to use.
- 2026-11-28: Live monitoring: overview dashboard of all machines, a tab per machine with system info, CPU (per core), memory, swap, load, uptime, storage, network and a sortable process list; add/edit/remove machines; host-key review and passphrase prompts; SSH setup guide.
- 2026-11-28: The app starts (`ssh-panel`) with a dark window listing the machines in `~/.config/ssh-panel/machines.json`. No monitoring yet.
- 2026-11-28: SSH connection core (not yet visible in the UI): key/agent/passphrase auth, host-key verification, automatic reconnection.
- 2026-11-28: Project documentation, requirements, and roadmap. No application functionality exists yet.
