# Current Status

**Last updated:** 2026-11-28

## Snapshot

| | |
|---|---|
| **Project** | ssh-panel: Python desktop app to monitor and manage Linux machines (local + SSH) |
| **Status** | Live monitoring of all three machines works (M-2) |
| **Phase** | PHASE-02 completed; PHASE-03 history or PHASE-04 terminal next |
| **Latest milestone** | M-2 Live monitoring of all three machines (2026-11-28) |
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
| History, terminal, management, alerts | Not implemented |

## Outstanding

- **Owner input:** Q-11 (license), Q-01 (confirm the three machines are enough), and the older Q-03..Q-10 in [`_notes_from_dev.md`](_notes_from_dev.md).
- **Research not started:** RES-05..RES-09.

## Upcoming priorities

1. PHASE-03 history: RES-05 storage research, then Q-03 (SQLite) and Q-04 (interval, retention, background collection) for the owner.
2. PHASE-04 terminal (research done in RES-04).

## Major outstanding issues

None open. Risks in [`development/KNOWN_ISSUES.md`](development/KNOWN_ISSUES.md) (RISK-05 PySide6 pin, RISK-06 GPL, RISK-07 asyncssh known_hosts pitfall, guarded by tests).

## Recent changes

- 2026-11-28: Phase 2 live monitoring implemented (MON-01..09).
- 2026-11-28: Architecture approved; Phase 1 foundation code (FND-02..05).
- 2026-11-28: Phase 1 research RES-01..04 and FND-01 architecture proposal.
- 2026-11-28: Documentation created from developer notes.

## Key facts for a new session

- Run: `python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'`, then `.venv/bin/ssh-panel`, `.venv/bin/pytest`, `.venv/bin/ruff check src tests`.
- Test machines: localhost (local), `ssh server`, `ssh tvpc` (aliases on the developer's desktop only). See [`testing/TEST_ENVIRONMENT.md`](testing/TEST_ENVIRONMENT.md); cloud sessions can use a local sshd.
- Approved stack: PySide6, asyncssh (with `bcrypt` extra) for monitoring, system `ssh` in QTermWidget for terminals, batched `/proc` collection, one asyncio worker thread, JSON config, host keys from known_hosts (ADR 0001).
- Management (Phase 5) and alerts (Phase 6) features still need their own approval.
