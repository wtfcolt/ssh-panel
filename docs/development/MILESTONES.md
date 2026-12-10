# Milestones

Do not declare a milestone complete until its criteria are verified. Tasks are in [`MASTER_ROADMAP.md`](MASTER_ROADMAP.md).

| ID | Name | Status | Completed |
|---|---|---|---|
| M-0 | Documentation foundation | Completed | 2026-11-28 |
| M-1 | Architecture approved and project skeleton | Completed | 2026-11-28 |
| M-2 | Live monitoring of all three machines | Completed | 2026-11-28 |
| M-3 | Historical data | Completed 2026-11-28 | Owner verified ("it all looks good") |
| M-4 | Integrated terminal | Completed 2026-11-28 | Owner verified ("it all looks good") |
| M-5 | System management | Completed 2026-11-28 | Owner verified ("looks good") |
| M-6 | Alerts, polish, first complete release | Completed 2026-11-28 | Owner verified ("looks good") |
| M-7 | Packaged and installable | Completed 2026-11-28 | Owner verified ("it looks good") |

## M-0: Documentation foundation

- **Goal:** Documentation system, inbox workflow, requirements, and roadmap in place so later sessions need no rediscovery.
- **Criteria:** All docs listed in `docs/README.md` exist with real content; inbox processed; status and roadmap consistent.
- **Verification (2026-11-28):** File set and cross-links reviewed manually. Documentation only; no code exists.
- **Outstanding:** Owner confirmation of doc conventions (Q-10).

## M-1: Architecture approved and project skeleton

- **Goal:** Core technology choices researched and approved; Python project set up.
- **Scope:** RES-01..04 (RES-05..08 as available), FND-01..05.
- **Criteria:** Research docs exist; TD-007 final; architecture overview approved by the owner; app skeleton launches a dark window; tests run; ssh-panel connects to `server` and `tvpc` with host key verification.
- **Verification (2026-11-28):** RES-01..04 docs; owner approved FND-01; on the developer desktop 36 tests passed, real-sshd test passed for `server` and `tvpc`, and `ssh-panel` opened a 1100x700 dark window on X11. A quick window grab looked plain dark grey; that the machine list and text render was confirmed only headless (automated test + screenshot), not by eye on the desktop.

## M-2: Live monitoring of all three machines

- **Goal:** First usable version.
- **Scope:** PHASE-02.
- **Verification (2026-11-28):** owner ran ssh-panel with the desktop, `server` and `tvpc` and reported "everything looked good"; 57 tests and the real-machine collector test passed on the desktop. Disconnect isolation and automatic reconnect are verified by automated tests; whether the owner also unplugged a machine by hand was not reported.
- **Criteria:** Desktop (local), `server`, and `tvpc` shown in the overview and tabbed views with every FR-DASH-03 metric; disconnecting one machine leaves the others updating; it reconnects automatically; machines can be added/edited/removed; no passwords stored.

## M-3: Historical data

- **Scope:** PHASE-03. **Criteria:** Metrics persist locally per machine across restarts and disconnects; graphs shown; polling and retention configurable.

## M-4: Integrated terminal

- **Scope:** PHASE-04. **Criteria:** Multiple labeled embedded sessions (SSH and local) with tabs, copy/paste, reconnection; external terminal launch works.

## M-5: System management

- **Scope:** PHASE-05, after the feature set is approved. **Criteria:** Every state-changing action is explicit and destructive ones confirmed; no automatic elevation.

## M-6: Alerts, polish, first complete release

- **Scope:** PHASE-06. **Criteria:** Alerts and notifications work; diagnostics shown on failures; full test pass recorded.

## M-7: Packaged and installable

- **Scope:** PHASE-07, after Q-09. **Criteria:** Documented install on the owner's machines.
