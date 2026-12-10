# Architecture Overview

## Implemented architecture (2026-11-28)

Phase 1 foundation only. Verified by the automated tests (see `docs/testing/TEST_ENVIRONMENT.md`).

| Package | What exists |
|---|---|
| `ssh_panel.config` | `Machine` model (local or ssh; alias or explicit host/port/user/key path), validation, refusal of secret fields, JSON store with atomic writes (0600), XDG paths |
| `ssh_panel.connections` | `SSHConnection` (asyncssh; key/agent auth only, passphrase in memory only, typed errors, command timeouts, connection-lost detection), `HostKeyStore` (known_hosts checking, unknown vs changed key, accepted keys appended, hashed, to `~/.ssh/known_hosts`), `Backoff`, `keep_connected()` reconnect loop |
| `ssh_panel.monitoring` | `parsers.py` (shared /proc, df, ps, os-release parsing), `script.py` (read-only remote scripts), `collectors.py` (LocalCollector, SSHCollector), `service.py` (MonitorService: background thread, asyncio task per machine, Qt signals), `models.py` |
| `ssh_panel.management` | Builds management scripts and the exit-status wrapper for command terminals. File operations use an SFTP channel on the authenticated SSH connection. Transfers stage data at the destination before publishing the file and preserve existing destination files. |
| `ssh_panel.ui` | Dark theme; main window with Overview dashboard cards and one tab per machine (system info, resources, Storage, Network, Processes); Manage machines dialog; host-key review and passphrase prompts; SSH setup guide |
| `ssh_panel.app` | Entry point; a broken config file is shown in the window, not overwritten |

Implemented since: terminal (Phase 4), history (Phase 3, TD-019), management (Phase 5, TD-020: `management/` builds scripts, `MonitorService.run_script` runs them once on the machine's connection, never with sudo), alerts (Phase 6, TD-021: `alerts/engine.py` on existing snapshots; tray and notifications in `ui/tray.py`), and a read-only connection check (`connections/diagnostics.py`). The local disk list comes from `/proc/self/mounts` + `statvfs` in a worker thread (a hung network mount cannot block the event loop).

## Planned architecture (from the developer notes)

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

## Approved architecture (FND-01)

Proposed 2026-11-28 from research RES-01..04 and **approved by the owner on 2026-11-28**. Parts marked in the table above are implemented; the rest is the plan. Decisions are TD-012..TD-018 in [`TECHNICAL_DECISIONS.md`](TECHNICAL_DECISIONS.md); summary in [ADR 0001](decisions/0001-core-stack-and-architecture.md).

### Stack

| Area | Choice | Research |
|---|---|---|
| Language | Python 3.11+ | RES-01, RES-04 |
| GUI | PySide6, Fusion style with dark palette | RES-01 |
| Remote monitoring and management commands | asyncssh, one persistent connection per machine | RES-03 |
| Terminals | pyside6-qtermwidget running the local shell or system `ssh <alias>` | RES-04 |
| Metrics | Batched `/proc` + `df` read; same parsers for local and remote | RES-02 |
| Configuration | JSON files in `$XDG_CONFIG_HOME/ssh-panel/` (stdlib only) | TD-018 |
| SSH key passphrases | asyncssh `bcrypt` extra (needed for encrypted OpenSSH keys; found in FND-05) | FR-SSH-04 |
| History | SQLite at `$XDG_DATA_HOME/ssh-panel/history.sqlite3`, own writer thread, raw/1-min/15-min tiers | TD-019, RES-05 |
| Tests | pytest; GUI tests with `QT_QPA_PLATFORM=offscreen`; SSH tests against a local sshd or asyncssh's test server | FND-04 |

### Threading model (per-machine isolation, FR-MON-04)

```text
 GUI thread (Qt event loop)                 Worker thread (one asyncio event loop)
 ─────────────────────────                  ──────────────────────────────────────
 Windows, dashboard, settings  ◄── Qt signals (queued, thread-safe) ── MonitorService
 Terminals (QTermWidget, own PTY;                                         │
   not on the worker thread)                      ┌────────────┬─────────┴───┬────────────┐
                                                  ▼            ▼             ▼
 Commands from UI ── call_soon_threadsafe ──►  MachineTask  MachineTask   MachineTask
                                               (local)      (server)      (tvpc)
                                               LocalCollector SSHCollector SSHCollector
```

- Each machine is one asyncio task with its own collector, poll timer, timeouts, and reconnect backoff. A slow or failing machine only delays its own task; an exception in one task is caught and reported as that machine's status.
- The GUI thread never does I/O. It receives immutable `Snapshot` objects through a Qt signal and renders them.
- The local collector reads `/proc` in-process (0.05 ms) on the worker loop; it never uses SSH (FR-MON-01).
- Terminals run in their own PTY processes managed by QTermWidget, independent of the monitoring connection, so a terminal and monitoring can fail separately.

### Command terminal tabs

Each confirmed custom or saved command run opens its own `TerminalSession` in the machine's Commands pane (MGMT-08, TD-020). Local runs use a local shell. Remote runs use system SSH with a remote PTY (TD-013, TD-017), independently of the monitoring connection.

The terminal displays live output and accepts input while the command runs. The wrapper prints the command's exit status, and the terminal keeps its output visible after the shell or SSH process exits. Closing the tab disposes of the session. Machine removal and application quit close the corresponding command tabs.

### Components and Python packages

```text
src/ssh_panel/
  app.py            entry point: QApplication, theme, main window, starts MonitorService
  config/           machine definitions and app settings; load/save JSON; never secrets
  connections/      SSHConnectionManager: asyncssh connect, host-key flow, passphrase prompt hook, backoff
  monitoring/
    collectors.py   Collector protocol: connect(), collect() -> Snapshot, close()
    local.py        LocalCollector (reads /proc directly)
    ssh.py          SSHCollector (batched script over the machine's connection)
    parsers.py      pure functions: text -> metric values (shared by both collectors)
    service.py      MonitorService: worker thread, asyncio loop, one task per machine
    models.py       Snapshot, MachineStatus, StaticInfo dataclasses
  history/          HistoryStore: SQLite writer thread, rollups, retention, queries via Qt signals
  terminal/         TerminalSession wrapper over QTermWidget; external terminal launcher
  management/       (Phase 5) explicit, confirmed actions only; separate from monitoring
  alerts/           (Phase 6)
  ui/               main window, overview dashboard, machine tabs, settings, SSH guide
tests/
```

A future agent collector (FR-MON-03) implements the same `Collector` protocol and returns the same `Snapshot`, so UI, history, and alerts do not change.

### Connection states

`Disconnected → Connecting → Connected → (poll ok …) → Error → Waiting(backoff) → Connecting …`. Backoff proposal: 2 s, doubling to a 60 s cap, reset after a successful poll. Host-key problems and authentication failures stop retrying and wait for the user, since retrying cannot fix them.

### Security rules in code

- Config files hold no passwords or passphrases (FR-SSH-01). Passphrases, if needed, are asked at connect time and kept only in memory for that connection.
- Host keys are verified against known_hosts; empty or `None` known_hosts is never passed (RES-03 pitfall). Unknown keys need explicit acceptance after the fingerprint is shown; changed keys are refused.
- The monitoring script only reads (`cat`, `df`, `ls`). Management uses a separate code path with confirmation (TD-010). No `sudo` is ever added automatically.

### Open architectural questions

Tracked as research tasks in the roadmap and as decisions in the inbox:

- Remote metric collection, SSH approach, and terminal widget: researched (RES-02..04), proposed above, awaiting approval.
- Local historical storage engine, default polling interval and retention (RES-05, Q-03, Q-04).
- Service management scope, e.g. systemd only (RES-06, Q-05).
- Packaging, distribution, and updates (RES-07, Q-09).

Once these are settled, record the outcome in [`TECHNICAL_DECISIONS.md`](TECHNICAL_DECISIONS.md) (and an ADR under `decisions/` for substantial ones) and update this document.
