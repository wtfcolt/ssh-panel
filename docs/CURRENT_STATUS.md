# Current Status

**Last updated:** 2026-11-28

## Snapshot

| | |
|---|---|
| **Project** | ssh-panel: Python desktop app to monitor and manage Linux machines (local + SSH) |
| **Status** | Approved concept; documentation and planning done; no code |
| **Phase** | PHASE-00 complete; PHASE-01 (research and architecture) next |
| **Latest milestone** | M-0 Documentation foundation (2026-11-28) |
| **Active task** | None ([`development/ACTIVE_TASK.md`](development/ACTIVE_TASK.md)) |

## Completed

- Documentation system, `CLAUDE.md`, and inbox workflow (DOC-01).
- Initial developer notes processed into requirements, scope, decisions, and roadmap (DOC-02).

## Outstanding

- **Owner input needed:** questions Q-01..Q-10 in the NEEDS MY INPUT section of [`_notes_from_dev.md`](_notes_from_dev.md). Most important for Phase 1: Q-01 (supported distros), Q-06 (SSH library vs `ssh`), Q-10 (doc conventions).
- **Research (authorized, not started):** RES-01..RES-09.
- **Implementation:** all of PHASE-01 setup through PHASE-07 is Awaiting Approval until the architecture is approved (M-1).

## Upcoming priorities

1. RES-01 GUI framework and RES-04 embedded terminal (evaluated together).
2. RES-03 SSH approach and RES-02 remote metric collection.
3. FND-01 architecture proposal for owner approval.
4. Then FND-02..05 and PHASE-02 Monitoring toward M-2 (live view of desktop, `server`, `tvpc`).

## Major outstanding issues

None (no code). Design risks are in [`development/KNOWN_ISSUES.md`](development/KNOWN_ISSUES.md).

## Recent changes

- 2026-11-28: Documentation created from developer notes; inbox cleaned; processed notes archived.

## Key facts for a new session

- Test machines: localhost (local), `ssh server`, `ssh tvpc` (aliases on the developer's desktop only). See [`testing/TEST_ENVIRONMENT.md`](testing/TEST_ENVIRONMENT.md).
- Approved: Linux, Python, agentless SSH for remote, direct local monitoring, local history, embedded + external terminal, dark theme, key-only SSH, read-only monitoring. PySide6 preferred, not final.
- Roadmap items are not implementation authorization. Check the item's status first.
