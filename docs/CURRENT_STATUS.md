# Current Status

**Last updated:** 2026-11-28

## Snapshot

| | |
|---|---|
| **Project** | ssh-panel: Python desktop app to monitor and manage Linux machines (local + SSH) |
| **Status** | Monitoring, history and terminals work (M-2..M-4); management and alerts implemented, verification pending |
| **Phase** | PHASE-05 management and PHASE-06 alerts implemented (approved 2026-11-28); verification pending |
| **Latest milestone** | M-3 Historical data and M-4 Integrated terminal (2026-11-28) |
| **Active task** | See [`development/ACTIVE_TASK.md`](development/ACTIVE_TASK.md) |

## Completed

- Documentation system, `CLAUDE.md`, and inbox workflow (DOC-01, DOC-02).
- Research RES-01 GUI, RES-02 remote metrics, RES-03 SSH, RES-04 terminal (2026-11-28).
- FND-01 architecture, **approved by the owner 2026-11-28**: [`architecture/OVERVIEW.md`](architecture/OVERVIEW.md), [ADR 0001](architecture/decisions/0001-core-stack-and-architecture.md), TD-007, TD-012..018.
- FND-02 project setup: `pyproject.toml`, `src/ssh_panel/`, ruff, `.gitignore`; dark window (verified headless).
- FND-03 configuration: machines in `~/.config/ssh-panel/machines.json`, validated, secrets refused.
- FND-04 tests: pytest, 36 pass + 1 optional real-sshd test (also passed against a local OpenSSH server).
- FND-05 connection core: verified against `server` and `tvpc` from the developer desktop (2026-11-28).

## Implementation state (precise)

| Item | State |
|---|---|
| Dark main window | Implemented; owner saw it on the X11 display with the machine list (Phase 1 version). |
| Live dashboard, machine tabs, storage/network/process views, manage-machines dialog, host-key and passphrase prompts, SSH guide (MON-01..09) | Implemented; 57 automated tests pass in the cloud (local machine, in-process SSH server, local sshd); headless screenshots checked. Verified against `server` and `tvpc`; owner checked the live window ("everything looked good"). |
| Config load/save/validation | Implemented; automated tests passed |
| SSH connect (key, agent, passphrase), host-key unknown/changed handling, timeouts, reconnect | Implemented; automated tests passed (36 on the developer desktop, Python 3.12.3); real-sshd test passed against `server` and `tvpc`. |
| Embedded terminals (local shell, `ssh` per machine), Terminals tab with tabs and split, copy/paste, reconnect, external terminal (TERM-01..04) | Implemented; tests pass in the cloud (local session and SSH to a local sshd); headless screenshot checked. Desktop suite and `server`/`tvpc` tests passed 2026-11-28. Owner checked the app ("it all looks good"). |
| History in SQLite with 1-minute and 15-minute rollups, History tab charts (1 h to 1 y), last-known values for offline machines, Settings dialog (HIST-01..04) | Implemented; 75 tests pass, 2 skipped (cloud); headless screenshot checked. Desktop suite and `server`/`tvpc` tests passed 2026-11-28. Owner checked the app ("it all looks good"). |
| End process, systemd services (start/stop/restart), journal logs, custom and saved commands; sudo only typed by the owner in an embedded terminal (MGMT-01..04, TD-020) | Implemented; tests pass in the cloud and on the developer desktop; read-only services/logs/connection check passed on `server` and `tvpc`. Owner check pending. |
| Alerts (CPU, memory, disk, offline) with desktop notifications, tray icon and close-to-tray, connection check, card reorder/hide, backup export/import (ALRT-01..07) | Implemented; tests pass in the cloud and on the developer desktop. Owner check (tray, notifications on Cinnamon) pending. |

## Outstanding

- **Owner input:** Q-01 (confirm the three machines are enough), Q-09 (distribution, low priority), Q-10 (doc file names) in [`_notes_from_dev.md`](_notes_from_dev.md).
- **Research:** RES-06 completed; RES-07/08 open; RES-09 deferred.

## Upcoming priorities

1. Verify PHASE-05 and PHASE-06 on the developer desktop and against `server`/`tvpc` (read-only), then the owner checks the new tabs, alerts and tray.
2. Then PHASE-07 packaging (Q-09) when the owner wants it.

## Major outstanding issues

None open. Risks in [`development/KNOWN_ISSUES.md`](development/KNOWN_ISSUES.md) (RISK-05 PySide6 pin, RISK-06 GPL, RISK-07 asyncssh known_hosts pitfall, guarded by tests).

## Recent changes

- 2026-11-28: Phase 5 management (MGMT-01..04) and Phase 6 alerts and polish (ALRT-01..07) implemented; GPL-3.0 license.
- 2026-11-28: Phase 3 history (HIST-01..04, RES-05, TD-019) and Phase 4 terminal (TERM-01..04) implemented.
- 2026-11-28: Phase 2 live monitoring implemented (MON-01..09).
- 2026-11-28: Architecture approved; Phase 1 foundation code (FND-02..05).
- 2026-11-28: Phase 1 research RES-01..04 and FND-01 architecture proposal.
- 2026-11-28: Documentation created from developer notes.

## Key facts for a new session

- Run: `python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'`, then `.venv/bin/ssh-panel`, `.venv/bin/pytest`, `.venv/bin/ruff check src tests`.
- Test machines: localhost (local), `ssh server`, `ssh tvpc` (aliases on the developer's desktop only). See [`testing/TEST_ENVIRONMENT.md`](testing/TEST_ENVIRONMENT.md); cloud sessions can use a local sshd.
- Approved stack: PySide6, asyncssh (with `bcrypt` extra) for monitoring, system `ssh` in QTermWidget for terminals, batched `/proc` collection, one asyncio worker thread, JSON config, host keys from known_hosts (ADR 0001).
- History defaults: 2 s poll, 24 h raw, 30 d 1-minute, 365 d 15-minute (TD-019). History is in `~/.local/share/ssh-panel/history.sqlite3`, settings in `~/.config/ssh-panel/settings.json`.
- Management actions run as the SSH user; root-only actions open `sudo …` in an embedded terminal where the owner types the password (TD-020). Never run start/stop/restart/kill against `server` or `tvpc` in tests without the owner's yes.
