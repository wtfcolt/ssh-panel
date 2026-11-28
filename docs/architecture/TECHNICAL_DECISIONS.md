# Technical Decisions

Record of significant decisions. Do not revisit a settled decision without new evidence or a compelling reason. For substantial decisions, also create an Architecture Decision Record (ADR) in `docs/architecture/decisions/NNNN-short-title.md` (the folder is created with the first ADR).

**Status values:** Approved (by the project owner), Preferred (direction stated, needs confirmation), Proposed (Claude's recommendation awaiting approval), Superseded.

## Summary

| ID | Decision | Status | Date |
|---|---|---|---|
| TD-001 | Primary platform is Linux; Windows not an initial requirement | Approved | 2026-11-28 |
| TD-002 | Local machine monitored directly, not via SSH to itself | Approved | 2026-11-28 |
| TD-003 | Remote machines monitored over SSH | Approved | 2026-11-28 |
| TD-004 | Historical metrics stored locally on the desktop | Approved | 2026-11-28 |
| TD-005 | Agentless deployment initially; design allows optional agent later | Approved | 2026-11-28 |
| TD-006 | Both embedded terminal and external terminal support | Approved | 2026-11-28 |
| TD-007 | GUI framework: PySide6 (Fusion + dark palette), Python 3.11+ | Approved | 2026-11-28 |
| TD-008 | Dark visual theme | Approved | 2026-11-28 |
| TD-009 | Key-based SSH auth; no stored passwords; agent and passphrase keys supported; host fingerprints verified | Approved | 2026-11-28 |
| TD-010 | Monitoring read-only by default; management separate and explicit; no automatic privilege elevation | Approved | 2026-11-28 |
| TD-011 | Documentation conventions (inbox and status file names) | Proposed | 2026-11-28 |
| TD-012 | Monitoring and management commands over asyncssh, one persistent connection per machine | Approved | 2026-11-28 |
| TD-013 | Terminals run system `ssh` (remote) or the user's shell (local) inside the embedded terminal | Approved | 2026-11-28 |
| TD-014 | Batched `/proc` + `df` collection script per poll; shared parsers for local and remote | Approved | 2026-11-28 |
| TD-015 | One asyncio worker thread with a task per machine; results to the GUI via Qt signals | Approved | 2026-11-28 |
| TD-016 | Host keys verified against `~/.ssh/known_hosts`; explicit accept for new hosts; changed keys refused | Approved | 2026-11-28 |
| TD-017 | Embedded terminal widget: pyside6-qtermwidget (fallback termqt) | Approved | 2026-11-28 |
| TD-018 | Machines may be defined by `~/.ssh/config` alias; config stored as JSON under XDG config dir | Approved | 2026-11-28 |

TD-001 to TD-010 come from the "Approved Technology and Design Decisions" table and requirement sections of the developer notes (processed 2026-11-28). The notes did not record alternatives considered; those will be documented if a decision is revisited.

## Details

### TD-001 to TD-006, TD-008: Approved platform and design decisions

- **Context:** Owner wants one desktop app to monitor their own Linux machines (desktop, TV-PC, remote server).
- **Decision:** As in the summary table.
- **Consequences:** Collectors need two implementations from the start (local and SSH). SSH collection relies on utilities and `/proc` available on the remote machine. History lives only on the desktop, so it is lost if the desktop's data is lost unless export/backup is added (Q-08).

### TD-007: GUI framework (Approved 2026-11-28)

- **Context:** Notes say "PySide6 is the preferred recommendation; confirm during research."
- **Research:** [RES-01](../research/RES-01-gui-framework.md) confirms PySide6 (LGPL/GPL, Linux wheels for glibc 2.34+, headless testing works) and [RES-04](../research/RES-04-embedded-terminal.md) found a working embedded terminal for it.
- **Proposed decision:** PySide6, Fusion style with a custom dark palette, Python 3.11+, installed from PyPI in a virtual environment. Approved by the owner with FND-01 on 2026-11-28.

### TD-009: SSH authentication and security (Approved)

- Never store SSH passwords in app configuration; prefer keys; support the system SSH agent and passphrase-protected keys; verify host fingerprints.
- **Open detail:** how passphrases are obtained at runtime (agent only vs prompt per session) is part of RES-03.

### TD-010: Read-only monitoring and explicit management (Approved)

- Monitoring never changes remote state. Management operations require explicit user interaction and confirmation for destructive actions. Commands never run with elevated privileges automatically.

### TD-011: Documentation conventions (Proposed)

- **Context:** The developer notes contain two conventions. The inbox header names `docs/_notes_from_dev.md` (inbox), `docs/_notes_processed.md` (processed history), and `CURRENT_STATUS.md`. The general repository-setup template names root-level `DEVELOPER_NOTES.md`, `PROCESSED_NOTES.md`, and `docs/CURRENT_STATE.md`.
- **Decision (proposed):** Keep the existing files and the inbox header's names: inbox at `docs/_notes_from_dev.md`, history at `docs/_notes_processed.md`, status at `docs/CURRENT_STATUS.md`. The template itself says to adapt to an existing structure rather than force a restructure, and the inbox file already existed.
- **Consequence:** The template's root-level `DEVELOPER_NOTES.md` / `PROCESSED_NOTES.md` were not created, to avoid two inboxes. Awaiting owner confirmation (inbox item Q-10).

### TD-012 to TD-018: Core stack and architecture (Approved 2026-11-28, FND-01)

Proposed 2026-11-28 from research RES-01..04. Full reasoning, measurements, and alternatives are in the research documents and [ADR 0001](decisions/0001-core-stack-and-architecture.md). The owner approved them with FND-01 on 2026-11-28 (decision card "Approve the Phase 1 architecture").

- **TD-012 asyncssh for monitoring:** persistent connection per machine; 14 ms per batched poll versus 238 ms for a new `ssh` per poll; typed timeouts and errors; reads the user's ssh config, agent, and known_hosts. Alternative: system `ssh` with ControlMaster (18 ms, subprocess per poll). [RES-03](../research/RES-03-ssh-approach.md).
- **TD-013 system `ssh` for terminals:** the terminal runs `ssh <alias>` so prompts, agent, and config behave exactly as in the owner's own terminal; the app never handles terminal passphrases. External terminal launches run the same command.
- **TD-014 collection method:** one `sh -s` script per poll reading `/proc` and `df -P`; static info once per connection; process list only on demand; local collector reads the same files in-process and uses the same parsers. [RES-02](../research/RES-02-remote-metrics.md).
- **TD-015 concurrency:** a single background thread runs an asyncio loop with one task per machine; the GUI thread never does I/O and receives snapshots via queued Qt signals. Failure of one task is contained to that machine (FR-MON-04).
- **TD-016 host keys:** verify against `~/.ssh/known_hosts` (and `UserKnownHostsFile`); unknown host refused until the user accepts the shown SHA256 fingerprint; accepted keys are appended (hashed) to `~/.ssh/known_hosts`, shared with the user's own `ssh` (owner decision 2026-11-28, Q-06); changed key refused with no in-app override; never pass empty or `None` known_hosts (verified to disable checking).
- **TD-017 terminal widget:** pyside6-qtermwidget behind a small `TerminalSession` interface; fallback termqt. Consequences: PySide6 version pinned to the binding's (RISK-05) and the app becomes a GPL combined work if distributed (RISK-06, Q-11). [RES-04](../research/RES-04-embedded-terminal.md).
- **TD-018 machine definitions:** a machine is either an ssh-config alias (for example `server`) or explicit host/port/user/key (FR-MACH-04), explicit fields overriding the alias. Stored as JSON in `$XDG_CONFIG_HOME/ssh-panel/` (default `~/.config/ssh-panel/`), stdlib only, plain text so it can be copied for backup (Q-08). No secrets.

### TD-019: History storage (Approved 2026-11-28, RES-05, Q-03, Q-04)

- **Decision:** SQLite (stdlib `sqlite3`, WAL) at `$XDG_DATA_HOME/ssh-panel/history.sqlite3`, written by one dedicated thread fed by a queue; the GUI never touches the database. One `samples` table (WITHOUT ROWID, key machine/tier/ts) holds three tiers: every poll, 1-minute averages, 15-minute averages. Disk usage per mount goes to a `disks` table every 15 minutes. Maintenance every 60 s builds rollups of finished buckets and deletes rows past retention.
- **Defaults (owner choice "2s poll, 1 day full, 1 year"):** poll every 2 s; every sample kept 24 h; 1-minute averages 30 days; 15-minute averages 365 days. All configurable in Settings. History is recorded only while the app runs.
- **Why:** no server or dependency; measured 129,600 inserts in 0.31 s, a 24 h query in 18 ms, about 8 to 9 MB per machine at steady state ([RES-05](../research/RES-05-history-storage.md)).

### TD-020: Management actions and privileges (Approved 2026-11-28, Q-05)

- **Decision:** Service and log management is systemd only (`systemctl`, `journalctl`). Every management action runs as the configured SSH user (or the local user) over a separate, explicit action path, never from the monitoring poll. Destructive actions (end process, stop/restart service, custom commands) are confirmed first. When an action needs root, the app does not elevate: it offers to open `sudo <command>` in an embedded terminal, where the owner types the sudo password into sudo itself. The app never sees, stores, or pipes a sudo password.
- **Why:** keeps the rules "never store passwords" and "never elevate automatically" while still making root-only actions one click plus the owner's own password.

### TD-021: Alerts, license (Approved 2026-11-28, Q-07, Q-11)

- **Alerts:** desktop notifications only (freedesktop notifications through Qt's tray icon); thresholds evaluated on the GUI side from snapshots already collected (no extra remote load). Defaults: CPU > 90 % for 5 min, memory > 90 %, any disk > 90 %, offline and back online.
- **License:** GPL-3.0, compatible with QTermWidget (RISK-06).

### TD-022: Installation and updates (Approved 2026-11-28, Q-09, RES-07)

- **Decision:** a user-level install script, no root: venv in `$XDG_DATA_HOME/ssh-panel/venv`, `~/.local/bin/ssh-panel` and `ssh-panel-update`, a menu entry and icon. Updates run `git pull --ff-only` in the checkout and reinstall the app; Qt downloads again only when its pinned version changes. pip runs with no timeout (slow links). Help → Update runs the same update in an embedded terminal.
- **Why:** the owner's internet is slow and a bundle (AppImage, .deb) re-downloads about 200 MB per update; Flatpak/Snap sandboxes conflict with ssh, `~/.ssh`, the agent and terminals.
