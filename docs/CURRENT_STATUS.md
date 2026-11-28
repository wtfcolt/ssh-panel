# Current Status

**Last updated:** 2026-11-28

## Snapshot

| | |
|---|---|
| **Project** | ssh-panel: Python desktop app to monitor and manage Linux machines (local + SSH) |
| **Status** | Phase 1 foundation built: app skeleton, config storage, tests, SSH connection core |
| **Phase** | PHASE-01 nearly done: FND-05 needs a check against `server`/`tvpc`; PHASE-02 Monitoring next |
| **Latest milestone** | M-0 Documentation foundation (2026-11-28); M-1 in progress |
| **Active task** | See [`development/ACTIVE_TASK.md`](development/ACTIVE_TASK.md) |

## Completed

- Documentation system, `CLAUDE.md`, and inbox workflow (DOC-01, DOC-02).
- Research RES-01 GUI, RES-02 remote metrics, RES-03 SSH, RES-04 terminal (2026-11-28).
- FND-01 architecture, **approved by the owner 2026-11-28**: [`architecture/OVERVIEW.md`](architecture/OVERVIEW.md), [ADR 0001](architecture/decisions/0001-core-stack-and-architecture.md), TD-007, TD-012..018.
- FND-02 project setup: `pyproject.toml`, `src/ssh_panel/`, ruff, `.gitignore`; dark window (verified headless).
- FND-03 configuration: machines in `~/.config/ssh-panel/machines.json`, validated, secrets refused.
- FND-04 tests: pytest, 33 pass + 1 optional real-sshd test (also passed against a local OpenSSH server).
- FND-05 connection core (implemented and tested; real-machine check outstanding).

## Implementation state (precise)

| Item | State |
|---|---|
| Dark main window listing machines | Implemented; automated test passed; screenshot checked headless. Not run on a real desktop display. |
| Config load/save/validation | Implemented; automated tests passed |
| SSH connect (key, agent, passphrase), host-key unknown/changed handling, timeouts, reconnect | Implemented; automated tests passed against in-process server; real-sshd test passed against a local OpenSSH sshd in the cloud container. **Not tested against `server` or `tvpc`.** |
| Monitoring, dashboard, history, terminal, management, alerts | Not implemented |

## Outstanding

- **Developer-desktop check:** `SSH_PANEL_TEST_HOST=server .venv/bin/pytest -m sshd` and the same with `tvpc`. This completes FND-05 and M-1.
- **Owner input:** Q-11 (license), Q-06 (may ssh-panel write to `~/.ssh/known_hosts`; currently it writes only to its own file), Q-01 (distros), and the older Q-03..Q-10 in [`_notes_from_dev.md`](_notes_from_dev.md).
- **Research not started:** RES-05..RES-09.

## Upcoming priorities

1. PHASE-02: worker thread + `MonitorService` (TD-015), MON-01 local collector, MON-02 SSH collector with the RES-02 script, shared parsers.
2. MON-03 overview dashboard, MON-05 status and reconnection display, MON-06 machine settings UI (including the host-key accept dialog and passphrase prompt).
3. Toward M-2: live view of desktop, `server`, `tvpc`.

## Major outstanding issues

None open. Risks in [`development/KNOWN_ISSUES.md`](development/KNOWN_ISSUES.md) (RISK-05 PySide6 pin, RISK-06 GPL, RISK-07 asyncssh known_hosts pitfall, guarded by tests).

## Recent changes

- 2026-11-28: Architecture approved; Phase 1 foundation code (FND-02..05).
- 2026-11-28: Phase 1 research RES-01..04 and FND-01 architecture proposal.
- 2026-11-28: Documentation created from developer notes.

## Key facts for a new session

- Run: `python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'`, then `.venv/bin/ssh-panel`, `.venv/bin/pytest`, `.venv/bin/ruff check src tests`.
- Test machines: localhost (local), `ssh server`, `ssh tvpc` (aliases on the developer's desktop only). See [`testing/TEST_ENVIRONMENT.md`](testing/TEST_ENVIRONMENT.md); cloud sessions can use a local sshd.
- Approved stack: PySide6, asyncssh (with `bcrypt` extra) for monitoring, system `ssh` in QTermWidget for terminals, batched `/proc` collection, one asyncio worker thread, JSON config, host keys from known_hosts (ADR 0001).
- Management (Phase 5) and alerts (Phase 6) features still need their own approval.
