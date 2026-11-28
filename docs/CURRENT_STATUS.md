# Current Status

**Last updated:** 2026-11-28

## Snapshot

| | |
|---|---|
| **Project** | ssh-panel: Python desktop app to monitor and manage Linux machines (local + SSH) |
| **Status** | Phase 1 research done; architecture proposed; no code |
| **Phase** | PHASE-01 in progress: RES-01..04 completed, FND-01 awaiting approval |
| **Latest milestone** | M-0 Documentation foundation (2026-11-28) |
| **Active task** | PHASE-01 foundation, waiting for owner approval of FND-01 ([`development/ACTIVE_TASK.md`](development/ACTIVE_TASK.md)) |

## Completed

- Documentation system, `CLAUDE.md`, and inbox workflow (DOC-01).
- Initial developer notes processed into requirements, scope, decisions, and roadmap (DOC-02).
- Research RES-01 GUI, RES-02 remote metrics, RES-03 SSH, RES-04 terminal (2026-11-28), with experiments against a local OpenSSH server.
- FND-01 architecture proposal: [`architecture/OVERVIEW.md`](architecture/OVERVIEW.md), [ADR 0001](architecture/decisions/0001-core-stack-and-architecture.md), TD-012..018 (Proposed).

## Outstanding

- **Owner input needed:** Q-12 (approve FND-01) unblocks all implementation. Also Q-11 (license), Q-06 (known_hosts writing), Q-01 (distros), and the older Q-03..Q-10 in [`_notes_from_dev.md`](_notes_from_dev.md).
- **Research not started:** RES-05..RES-09 (RES-08 waits on Q-01).
- **Implementation:** FND-02..05 and PHASE-02..07 are Awaiting Approval until FND-01 is approved (M-1).

## Upcoming priorities

1. Owner approval of FND-01 (Q-12).
2. FND-02 project setup (skeleton dark window), FND-04 tests, FND-03 config, FND-05 connection core.
3. PHASE-02 Monitoring toward M-2 (live view of desktop, `server`, `tvpc`).

## Major outstanding issues

None (no code). Design risks are in [`development/KNOWN_ISSUES.md`](development/KNOWN_ISSUES.md).

## Recent changes

- 2026-11-28: Phase 1 research RES-01..04 and FND-01 architecture proposal.
- 2026-11-28: Documentation created from developer notes; inbox cleaned; processed notes archived.

## Key facts for a new session

- Test machines: localhost (local), `ssh server`, `ssh tvpc` (aliases on the developer's desktop only). See [`testing/TEST_ENVIRONMENT.md`](testing/TEST_ENVIRONMENT.md).
- Approved: Linux, Python, agentless SSH for remote, direct local monitoring, local history, embedded + external terminal, dark theme, key-only SSH, read-only monitoring.
- Proposed (not approved): PySide6, asyncssh for monitoring, system `ssh` in QTermWidget for terminals, batched `/proc` collection, asyncio worker thread, JSON config (ADR 0001).
- Cloud sessions can test SSH against a local sshd; see [`testing/TEST_ENVIRONMENT.md`](testing/TEST_ENVIRONMENT.md).
- Roadmap items are not implementation authorization. Check the item's status first.
