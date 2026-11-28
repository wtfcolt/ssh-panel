# Architecture Overview

## Implemented architecture

**None.** As of 2026-11-28 the repository contains documentation only. There is no source code, dependency manifest, or build tooling.

## Planned architecture (not yet approved in detail)

Everything below comes from the developer notes plus approved decisions in [`TECHNICAL_DECISIONS.md`](TECHNICAL_DECISIONS.md). Component boundaries are confirmed (NFR-05); internal designs, libraries, and data formats are **not decided** and are the subject of Phase 1 research (see [`../development/MASTER_ROADMAP.md`](../development/MASTER_ROADMAP.md)).

### Language and platform

- Python (TR-01), Linux desktop (TR-02). Windows not an initial target (TR-03).
- GUI: PySide6 preferred, to be confirmed by research RES-01 (TD-007).

### Logical components

The notes require these to be separate logical components:

| Component | Responsibility | Key requirements |
|---|---|---|
| **Configuration** | Machine configurations and app settings; no passwords stored. | FR-MACH-03/04, FR-SSH-01 |
| **Connection management** | SSH connections per remote machine: key/agent auth, passphrase keys, host fingerprint verification, reconnection with backoff, isolation between machines. | FR-SSH-*, FR-MON-04/05 |
| **Monitoring** | Collectors that produce metrics and system information. A *local collector* reads local system interfaces directly; an *SSH collector* runs standard Linux utilities over SSH. Collector interface must allow a future *agent collector*. Read-only. | FR-MON-*, FR-MON-03 |
| **Historical storage** | Local store of metrics per machine; retention; survives disconnects. | FR-HIST-* |
| **Terminal** | Embedded terminals (SSH for remote, local shell for local), tabs/splits, and launching an external terminal. | FR-TERM-* |
| **System management** | Explicit, confirmed state-changing operations: process termination, services, logs, custom/saved commands. Separate from monitoring. | FR-PROC-03, FR-MGMT-* |
| **Alerts** | Threshold evaluation and notifications. | FR-ALRT-* |
| **UI** | Dark-themed PySide6 (pending) GUI: overview dashboard, tabbed machine views, detail views with graphs, settings, SSH setup guide. | FR-DASH-*, UX-* |

### Intended data flow (conceptual)

```text
 Configuration ──► Connection management ──► Collectors (local / SSH / future agent)
                                                     │ metrics, system info, status
                                                     ▼
                                  ┌──────────── Monitoring core ────────────┐
                                  │                                         │
                                  ▼                                         ▼
                        Historical storage                            Alerts
                                  │                                         │
                                  └──────────────► UI ◄─────────────────────┘

 UI ──(explicit user action + confirmation)──► System management ──► Connection management
 UI ──► Terminal ──► Connection management (remote) / local shell (local)
```

### Architectural constraints

1. **Agentless first** (TD-005): nothing is installed on monitored machines.
2. **Per-machine isolation** (FR-MON-04): a slow, hung, or disconnected machine must not block the UI or other machines. Collection must run off the GUI thread.
3. **Read-only monitoring** (FR-MON-06): the monitoring path never changes remote state; management is a separate code path.
4. **No automatic elevation** (FR-TERM-12): no `sudo` or equivalent issued automatically.
5. **Low overhead** (NFR-03): collection should minimize SSH round trips and remote CPU cost.
6. **Extensible collectors** (FR-MON-03): the collector abstraction must allow an agent-based collector later without changes to the UI or storage.

### Open architectural questions

Tracked as research tasks in the roadmap and as decisions in the inbox:

- Remote metric collection method and efficiency (RES-02).
- SSH library vs system `ssh` executable, for monitoring and for terminals (RES-03, Q-06).
- Embedded terminal widget approach in the chosen GUI framework (RES-04).
- Local historical storage engine, default polling interval and retention (RES-05, Q-03, Q-04).
- Service management scope, e.g. systemd only (RES-06, Q-05).
- Packaging, distribution, and updates (RES-07, Q-09).

Once these are settled, record the outcome in [`TECHNICAL_DECISIONS.md`](TECHNICAL_DECISIONS.md) (and an ADR under `decisions/` for substantial ones) and update this document.
