# Master Roadmap

The central plan for ssh-panel. Phases follow the "Initial Development Roadmap" in the developer notes (processed 2026-11-28), with a research phase made explicit and packaging added.

> The notes say: "These phases are a proposed roadmap, not authorization to implement every feature immediately. Research and document the architecture before beginning implementation."

## Conventions

- **IDs:** `PHASE-NN` for phases, `M-N` for milestones (see [`MILESTONES.md`](MILESTONES.md)), `RES-NN` research, and `<AREA>-NN` tasks (FND, MON, HIST, TERM, MGMT, ALRT, PKG, DOC). Requirement IDs (FR-, NFR-, TR-, UX-) are in [`../project/REQUIREMENTS.md`](../project/REQUIREMENTS.md). Question IDs (Q-NN) are in the inbox's NEEDS MY INPUT section.
- **Statuses:** Not Started, In Progress, Blocked, Awaiting Approval, Awaiting Clarification, Completed, Deferred.
- **Kind:** *Research* tasks are authorized now. *Implementation* tasks were Awaiting Approval until the owner approved the Phase 1 architecture (approved 2026-11-28); PHASE-02..04 tasks may now proceed in order. Proposed features ("investigate" in the notes) need their own approval even after M-1.
- **Priority:** P1 (needed for the first usable version), P2 (planned), P3 (later or nice to have).
- Never mark a task Completed without verification.

## Overview

| Phase | Name | Milestone | Status |
|---|---|---|---|
| PHASE-00 | Documentation foundation | M-0 | Completed (docs only) |
| PHASE-01 | Foundation: research, architecture, project setup | M-1 | Completed 2026-11-28 |
| PHASE-02 | Monitoring | M-2 | Completed 2026-11-28 |
| PHASE-03 | Historical data | M-3 | Completed 2026-11-28 |
| PHASE-04 | Terminal | M-4 | Completed 2026-11-28 |
| PHASE-05 | System management | M-5 | Completed 2026-11-28 |
| PHASE-06 | Alerts and polish | M-6 | Completed 2026-11-28 |
| PHASE-07 | Packaging and distribution | M-7 | Completed 2026-11-28 |

## Next up

1. Verify the Files tab on the configured remote machines.
2. Review Q-01 and Q-10. [Developer inbox](../_notes_from_dev.md)

---

## PHASE-00: Documentation foundation

| ID | Task | Status | Notes |
|---|---|---|---|
| DOC-01 | Create documentation structure, CLAUDE.md, README, inbox workflow | Completed 2026-11-28 | Verified by review of file set and links |
| DOC-02 | Process initial developer notes into docs | Completed 2026-11-28 | See `_notes_processed.md` |
| DOC-03 | Confirm documentation conventions (TD-011) | Awaiting Clarification | Q-10 |

## PHASE-01: Foundation (research, architecture, setup)

### Research (authorized)

| ID | Task | Pri | Status | Depends on | Completion criteria |
|---|---|---|---|---|---|
| RES-01 | Confirm GUI framework (PySide6 preferred): Linux support, dark theming, charts/graphs options, licensing, packaging impact | P1 | Completed 2026-11-28 | | [RES-01](../research/RES-01-gui-framework.md); TD-007 updated |
| RES-02 | Efficient agentless remote metrics: which utilities / `/proc` files, batching many reads into one command per poll, persistent connection vs per-poll, remote overhead, parsing robustness across distros | P1 | Completed 2026-11-28 | | [RES-02](../research/RES-02-remote-metrics.md); cost measured on a local sshd, to re-measure on real machines in MON-02 |
| RES-03 | SSH approach: Python SSH library vs system `ssh` (ControlMaster), for monitoring and terminals; agent support, passphrase keys, host key verification and known_hosts, reading `~/.ssh/config` aliases like `server`/`tvpc` | P1 | Completed 2026-11-28 | | [RES-03](../research/RES-03-ssh-approach.md); recommendation for Q-06 recorded in the inbox |
| RES-04 | Embedded terminal: terminal-emulator widget options in the chosen GUI framework, PTY handling for local shell, tabs/splits, copy/paste, history; launching an external terminal | P1 | Completed 2026-11-28 | RES-01, RES-03 | [RES-04](../research/RES-04-embedded-terminal.md); risks RISK-05, RISK-06 |
| RES-05 | Local historical storage: engine options (e.g. SQLite and alternatives), schema per machine, downsampling, default polling interval and retention | P2 | Completed 2026-11-28 | RES-02 | [RES-05](../research/RES-05-history-storage.md); owner chose 2 s poll, 24 h raw, 1 year history (Q-03, Q-04) |
| RES-06 | Service and log management: systemd/`systemctl` and journald scope, permissions without automatic elevation, non-systemd machines | P2 | Completed 2026-11-28 | RES-03 | [RES-06](../research/RES-06-service-log-management.md); systemd only, sudo typed by the owner in a terminal (Q-05, TD-020) |
| RES-07 | Packaging, distribution, and update options for a Python/PySide6 Linux desktop app | P3 | Completed 2026-11-28 | RES-01 | [RES-07](../research/RES-07-packaging.md); recommends a user-level install script (Q-09) |
| RES-08 | Supported Linux distributions and versions (desktop and monitored machines), starting from the three real machines | P1 | Awaiting Clarification | Q-01 | Supported-platform list in REQUIREMENTS (TR-05) |
| RES-09 | Notification providers beyond desktop notifications | P3 | Deferred (owner chose desktop notifications only, Q-07) | Q-07 | Research doc if owner wants more than desktop notifications |

### Architecture and setup (implementation, needs approval)

| ID | Task | Pri | Status | Depends on | Completion criteria |
|---|---|---|---|---|---|
| FND-01 | Architecture proposal: components (NFR-05), collector interface allowing a future agent (FR-MON-03), threading/async model for per-machine isolation (FR-MON-04), config and data locations | P1 | Completed 2026-11-28 | RES-01..04 | `architecture/OVERVIEW.md` and ADR 0001; owner approved 2026-11-28 |
| FND-02 | Python project setup: layout (`src/`, `tests/`), dependency management, `.gitignore`, lint/format, run instructions | P1 | Completed 2026-11-28 | FND-01 | `pyproject.toml`, `src/` layout, ruff, `.gitignore`; dark window verified headless (test + screenshot); run steps in README |
| FND-03 | Configuration storage: machine configs (FR-MACH-04), app settings, no passwords (FR-SSH-01) | P1 | Completed 2026-11-28 | FND-01 | JSON store with validation and secret refusal; 14 tests pass |
| FND-04 | Testing setup: framework, structure, SSH test target for environments without `server`/`tvpc` | P1 | Completed 2026-11-28 | FND-02 | pytest suite (37 tests, offscreen GUI, in-process SSH server, optional real-sshd test); `docs/testing/` updated |
| FND-05 | Connection management core: key/agent auth, passphrase keys, host fingerprint verification, reconnection with backoff | P1 | Completed 2026-11-28 | FND-01, RES-03 | Mismatch refusal, reconnect, agent, passphrase, timeouts verified by tests; real-sshd test passed against `server` and `tvpc` from the developer desktop (36 passed + sshd test) |

## PHASE-02: Monitoring

| ID | Task | Pri | Status | Depends on | Requirements |
|---|---|---|---|---|---|
| MON-01 | Local collector (direct system interfaces) | P1 | Completed 2026-11-28: `monitoring/collectors.py` LocalCollector; tests pass; verified by owner on the real machines | FND-01 | FR-MON-01, FR-DASH-03 |
| MON-02 | SSH collector (agentless, standard utilities) | P1 | Completed 2026-11-28: SSHCollector + read-only `script.py`; tests pass (in-process server, local sshd); verified by owner on the real machines | FND-05, RES-02 | FR-MON-02, FR-DASH-03 |
| MON-03 | Overview dashboard: all machines at once | P1 | Completed 2026-11-28: `ui/dashboard.py` cards; headless test + screenshot; verified by owner on the real machines | MON-01 | FR-DASH-01, UX-01/02 |
| MON-04 | Tabbed per-machine views and detailed machine views | P1 | Completed 2026-11-28: `ui/machine_view.py` tab per machine; verified by owner on the real machines | MON-03 | FR-DASH-02, FR-DASH-04 |
| MON-05 | Connection status display and automatic reconnection; failure isolation | P1 | Completed 2026-11-28: status badges, backoff reconnect, needs-action button; tests pass; verified by owner on the real machines | MON-02 | FR-MON-04/05, NFR-01 |
| MON-06 | Machine settings UI: add/edit/remove machines | P1 | Completed 2026-11-28: Machines → Manage machines dialog; saves JSON; verified by owner on the real machines | FND-03 | FR-MACH-03/04 |
| MON-07 | In-app SSH setup and troubleshooting guide | P2 | Completed 2026-11-28: Help → SSH setup guide; verified by owner on the real machines | FND-05 | FR-SSH-07 |
| MON-08 | Process list: PID, name, owner, CPU/memory, sorting (read-only) | P1 | Completed 2026-11-28: Processes tab, sortable and filterable, on-demand `ps` every 3 s while visible; verified by owner on the real machines | MON-01, MON-02 | FR-PROC-01/02 |
| MON-09 | Storage devices and network activity views | P1 | Completed 2026-11-28: Storage and Network tabs; verified by owner on the real machines | MON-01, MON-02 | FR-MON-07/08 |

## PHASE-03: Historical data

| ID | Task | Pri | Status | Depends on | Requirements |
|---|---|---|---|---|---|
| HIST-01 | Local historical metric storage per machine, survives disconnects | P2 | Completed 2026-11-28 | RES-05, MON-01 | FR-HIST-01/03/04; tests pass (cloud, desktop, server, tvpc); owner checked the app |
| HIST-02 | Historical graphs (CPU, memory, disk, network) | P2 | Completed 2026-11-28 | HIST-01 | FR-HIST-02, FR-DASH-04; tests pass (cloud, desktop, server, tvpc); owner checked the app |
| HIST-03 | Configurable polling interval and retention | P2 | Completed 2026-11-28 | HIST-01, Q-04 | FR-MON-09, FR-HIST-06; tests pass (cloud, desktop, server, tvpc); owner checked the app |
| HIST-04 | Last-known metrics for unavailable machines | P2 | Completed 2026-11-28 | HIST-01 | FR-HIST-05; tests pass (cloud, desktop, server, tvpc); owner checked the app |

## PHASE-04: Terminal

| ID | Task | Pri | Status | Depends on | Requirements |
|---|---|---|---|---|---|
| TERM-01 | Embedded SSH terminal for remote machines; local terminal for local machine | P2 | Completed 2026-11-28 | RES-04, FND-05 | FR-TERM-01/02/09/11; tests pass (cloud, desktop, server, tvpc); owner checked the app |
| TERM-02 | Multiple sessions with tabs, optional splits, clear machine labeling | P2 | Completed 2026-11-28 | TERM-01 | FR-TERM-03/04/05; tests pass (cloud, desktop, server, tvpc); owner checked the app |
| TERM-03 | Command history, copy/paste, reconnection | P2 | Completed 2026-11-28 | TERM-01 | FR-TERM-06/07/08; tests pass (cloud, desktop, server, tvpc); owner checked the app |
| TERM-04 | Open machine in an external terminal application | P2 | Completed 2026-11-28 | RES-04 | FR-TERM-10; tests pass (cloud, desktop, server, tvpc); owner checked the app |

## PHASE-05: System management (proposed feature set, "investigate")

| ID | Task | Pri | Status | Depends on | Requirements |
|---|---|---|---|---|---|
| MGMT-01 | Terminate processes with explicit action and confirmation | P2 | Completed 2026-11-28 | MON-08 | FR-PROC-03, FR-MGMT-07; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| MGMT-02 | Inspect services; start/stop/restart with confirmation | P2 | Completed 2026-11-28 | RES-06, Q-05 | FR-MGMT-01/02/07; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| MGMT-03 | Inspect recent system logs | P2 | Completed 2026-11-28 | RES-06 | FR-MGMT-03; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| MGMT-04 | Execute custom commands; saved command shortcuts | P3 | Completed 2026-11-28 | FND-05 | FR-MGMT-05/06; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |

## PHASE-06: Alerts and polish (proposed feature set)

| ID | Task | Pri | Status | Depends on | Requirements |
|---|---|---|---|---|---|
| ALRT-01 | Configurable thresholds and high-utilization alerts | P2 | Completed 2026-11-28 | HIST-01 | FR-ALRT-01/02; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| ALRT-02 | Disconnect/reconnect notifications; desktop notifications | P2 | Completed 2026-11-28 | MON-05 | FR-ALRT-03/04; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| ALRT-03 | Dashboard customization | P3 | Completed 2026-11-28 | MON-03 | FR-DASH-05; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| ALRT-04 | Error handling and connection diagnostics | P2 | Completed 2026-11-28 | MON-05 | NFR-06; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| ALRT-05 | Comprehensive testing pass against all three machines | P1 | Completed 2026-11-28 | All above | Testing docs updated |
| ALRT-06 | Config and layout backup/export | P3 | Completed 2026-11-28 | Q-08 | FR-MACH-05; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |
| ALRT-07 | System tray icon: minimize to tray, keep monitoring in the background, restore on click; pairs with desktop notifications (ALRT-02). Check desktop support first (some desktops, e.g. GNOME, show tray icons only with an extension; assumption, to verify) | P2 | Completed 2026-11-28 | MON-03 | UX-04; tests pass (cloud, desktop, read-only server/tvpc); owner checked the app |

## PHASE-07: Packaging and distribution

| ID | Task | Pri | Status | Depends on | Requirements |
|---|---|---|---|---|---|
| PKG-01 | Packaging and installation method | P3 | Completed 2026-11-28 | RES-07, Q-09 | TR-06 ; install script built and tested in the cloud (owner chose it 2026-11-28, TD-022) |
| PKG-02 | Update mechanism | P3 | Completed 2026-11-28 | PKG-01, Q-09 | TR-06 ; `ssh-panel-update` / Help → Update tested in the cloud |

## December 2026 developer notes

| ID | Task | Status | Depends on | Requirements |
|---|---|---|---|---|
| MON-10 | Open a machine tab with a single Overview card click | Completed 2026-12-10 (Qt test) | MON-03/04 | FR-DASH-06 |
| HIST-05 | Add 15- and 30-minute history ranges | Completed 2026-12-10 (Qt and SQLite history test) | HIST-02 | FR-HIST-07 |
| MGMT-05 | Stream custom command output in the Commands pane | Completed 2026-12-10 (local and in-process SSH tests) | MGMT-04 | FR-MGMT-08 |
| MGMT-06 | Browse and transfer individual files over SFTP | Completed 2026-12-10 (in-process SFTP round trip) | FND-05, remote SFTP subsystem | FR-MGMT-09 |
| MGMT-07 | Add a two-pane file browser, parent buttons, drag-and-drop, double-click transfers, and a queue | Completed 2026-12-10 (Qt and in-process SFTP tests) | MGMT-06 | FR-MGMT-10 |
| MGMT-08 | Replace the Commands output area with one embedded terminal tab per custom or saved command run and one Run action | Completed 2026-12-10 (local PTY and in-process SSH tests) | MGMT-04/05, TERM-01/02, TD-020 | FR-MGMT-07/08/11 |

## Future / deferred

| ID | Idea | Status |
|---|---|---|
| FUT-01 | Optional lightweight monitoring agent (collector interface must allow it) | Deferred |
| FUT-02 | Windows compatibility | Deferred (not an initial requirement) |

## Change history

- 2026-11-28: Roadmap created from developer notes.
- 2026-11-28: RES-01..04 completed; FND-01 proposal written and approved by the owner.
- 2026-11-28: PHASE-02 MON-01..09 completed and verified by the owner.
- 2026-11-28: ALRT-07 system tray added from note N-004 (idea, awaiting approval).
- 2026-11-28: FND-02..05 completed; FND-05 verified against `server` and `tvpc`.
