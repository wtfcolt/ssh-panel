# Requirements

Requirements from the developer notes, with stable IDs for use in the roadmap, plans, and tests.

**Status key**

- **Confirmed:** stated as a requirement or approved decision in the developer notes.
- **Proposed:** the notes say "investigate" or the item depends on research; needs research and approval before it is treated as confirmed.
- **Open:** depends on an unresolved question (see [`../_notes_from_dev.md`](../_notes_from_dev.md), NEEDS MY INPUT section).

See [Current Status](../CURRENT_STATUS.md) for implementation and verification.

---

## Functional requirements

### Machines and configuration (FR-MACH)

| ID | Requirement | Status |
|---|---|---|
| FR-MACH-01 | Monitor multiple Linux machines from one central interface. Initial set: primary desktop PC (local), TV-PC, remote server. | Confirmed |
| FR-MACH-02 | Support adding additional machines without architectural changes. | Confirmed |
| FR-MACH-03 | Provide a settings interface for adding, editing, and removing machines. | Confirmed |
| FR-MACH-04 | Each machine configuration includes: display name, IP address or hostname, SSH port (default 22), SSH username, SSH private-key location. | Confirmed |
| FR-MACH-05 | Backup/export of machine configurations and dashboard layouts. | Open (Q-08) |

### Dashboard and machine views (FR-DASH)

| ID | Requirement | Status |
|---|---|---|
| FR-DASH-01 | Overview dashboard showing all configured machines simultaneously. | Confirmed |
| FR-DASH-02 | Alternative tabbed layout where each machine has its own dedicated view. | Confirmed |
| FR-DASH-03 | Each machine displays: CPU utilization; CPU model and processor info; memory usage and available memory; storage devices, capacity, and free space; network upload/download activity; uptime; load average; running process count; OS and kernel info; connection status. | Confirmed |
| FR-DASH-04 | Detailed machine views with historical performance graphs and additional system information. | Confirmed (graphs depend on FR-HIST) |
| FR-DASH-05 | Dashboard customization. | Proposed (Phase 6) |
| FR-DASH-06 | A single click on an Overview card opens the machine's main tab. | Confirmed |

### Monitoring (FR-MON)

| ID | Requirement | Status |
|---|---|---|
| FR-MON-01 | Monitor the local machine directly through local system interfaces, not by SSH to itself. | Confirmed |
| FR-MON-02 | Monitor remote machines over SSH using standard Linux utilities, with no software installed on the monitored machine (agentless). | Confirmed |
| FR-MON-03 | Design the monitoring subsystem so an optional lightweight agent could be introduced later. | Confirmed (design constraint) |
| FR-MON-04 | A disconnected machine must not affect monitoring of other machines. | Confirmed |
| FR-MON-05 | Automatic reconnection with sensible retry intervals. | Confirmed (intervals TBD) |
| FR-MON-06 | Monitoring is read-only by default. | Confirmed |
| FR-MON-07 | Monitor network traffic and system resource trends. | Confirmed |
| FR-MON-08 | Display mounted storage devices and their utilization. | Confirmed |
| FR-MON-09 | Configurable polling intervals. | Proposed (default Q-04) |

### Processes (FR-PROC)

| ID | Requirement | Status |
|---|---|---|
| FR-PROC-01 | Display running processes with PID, name, owner, and resource consumption. | Confirmed |
| FR-PROC-02 | Sort processes by CPU and memory utilization. | Confirmed |
| FR-PROC-03 | Terminate processes through an explicit user action, with confirmation. | Confirmed |

### SSH connections and security (FR-SSH)

| ID | Requirement | Status |
|---|---|---|
| FR-SSH-01 | Never store SSH passwords in application configuration. | Confirmed |
| FR-SSH-02 | Prefer SSH key authentication. | Confirmed |
| FR-SSH-03 | Support the system SSH agent where available. | Confirmed |
| FR-SSH-04 | Support passphrase-protected SSH keys. | Confirmed |
| FR-SSH-05 | Verify SSH host fingerprints. | Confirmed |
| FR-SSH-06 | No separate monitoring agent required for initial deployment. | Confirmed |
| FR-SSH-07 | In-app instructional section explaining how to: generate SSH keys; deploy public keys to remote machines; configure key permissions; verify passwordless SSH access; troubleshoot authentication and connection issues. | Confirmed |

### Integrated console (FR-TERM)

| ID | Requirement | Status |
|---|---|---|
| FR-TERM-01 | Interactive SSH terminal for every remote machine. | Confirmed |
| FR-TERM-02 | Locally executed terminal for the local machine. | Confirmed |
| FR-TERM-03 | Multiple simultaneous terminal sessions. | Confirmed |
| FR-TERM-04 | Clearly identify the machine associated with each terminal. | Confirmed |
| FR-TERM-05 | Terminal tabs and optional split-terminal layouts. | Confirmed |
| FR-TERM-06 | Command history. | Confirmed |
| FR-TERM-07 | Copy and paste. | Confirmed |
| FR-TERM-08 | Reconnection support. | Confirmed |
| FR-TERM-09 | Embedded terminal functionality. | Confirmed |
| FR-TERM-10 | Option to open an external terminal application. | Confirmed |
| FR-TERM-11 | Commands on remote machines run as the configured SSH user. | Confirmed |
| FR-TERM-12 | Never automatically execute commands with elevated privileges. | Confirmed |

### System management (FR-MGMT), to investigate

The notes say "Investigate adding" for this whole section.

| ID | Requirement | Status |
|---|---|---|
| FR-MGMT-01 | Inspect system services. | Proposed (Q-05: systemd only?) |
| FR-MGMT-02 | Start, stop, and restart services. | Proposed |
| FR-MGMT-03 | Inspect recent system logs. | Proposed |
| FR-MGMT-04 | Inspect and terminate processes (see FR-PROC). | Proposed |
| FR-MGMT-05 | Execute custom commands. | Proposed |
| FR-MGMT-06 | Save frequently used commands as reusable shortcuts. | Proposed |
| FR-MGMT-07 | Management operations require explicit user interaction and confirmation for potentially destructive actions. | Confirmed (applies whenever management exists) |
| FR-MGMT-08 | Display stdout and stderr in the Commands pane as output arrives from a running command. | Confirmed |
| FR-MGMT-09 | Browse remote directories and upload and download files over SFTP as the configured SSH user. | Confirmed |
| FR-MGMT-10 | Show local and remote directories side by side with parent navigation. Queue file copies between panes by dragging or double-clicking. | Confirmed |
| FR-MGMT-11 | Use a single Run action for custom and saved commands. Open each run in its own embedded terminal tab in the lower part of the machine's Commands pane, with live output and interactive input. | Confirmed (N-009, MGMT-08) |

### Historical monitoring and alerts (FR-HIST, FR-ALRT), to investigate

| ID | Requirement | Status |
|---|---|---|
| FR-HIST-01 | Store historical metrics locally on the desktop running the application. | Confirmed (approved decision) |
| FR-HIST-02 | Historical CPU, memory, disk, and network graphs. | Proposed |
| FR-HIST-03 | Historical data is associated with its machine. | Confirmed |
| FR-HIST-04 | Previously collected history is not lost when a machine disconnects. | Confirmed |
| FR-HIST-05 | Show last-known metrics when a machine becomes unavailable. | Proposed |
| FR-HIST-06 | Configurable historical data retention. | Proposed (default Q-04) |
| FR-HIST-07 | Select the last 15 minutes or last 30 minutes in the History tab. | Confirmed |
| FR-ALRT-01 | Configurable resource thresholds. | Proposed |
| FR-ALRT-02 | Alerts for high resource utilization. | Proposed |
| FR-ALRT-03 | Notifications when machines disconnect or reconnect. | Proposed |
| FR-ALRT-04 | Desktop notifications. | Proposed (other providers: Q-07) |

---

## Non-functional requirements (NFR)

| ID | Requirement | Status |
|---|---|---|
| NFR-01 | Reliability: one failing machine or connection must not degrade the rest of the app. | Confirmed |
| NFR-02 | Security is a priority (see FR-SSH, FR-TERM-12, FR-MGMT-07). | Confirmed |
| NFR-03 | Low resource consumption, on both the desktop and the monitored machines. | Confirmed |
| NFR-04 | Ease of use. | Confirmed |
| NFR-05 | Modular, extensible architecture; monitoring, connection management, terminal, historical storage, and system management are separate logical components. | Confirmed |
| NFR-06 | Clear error handling and connection diagnostics. | Proposed (Phase 6) |

## Technical and compatibility requirements (TR)

| ID | Requirement | Status |
|---|---|---|
| TR-01 | Implemented in Python. | Confirmed (project topic) |
| TR-02 | Primary platform is Linux. | Confirmed |
| TR-03 | Windows compatibility is not an initial requirement. | Confirmed |
| TR-04 | GUI framework: PySide6 preferred; confirm during research. | Confirmed preference, pending research (RES-01) |
| TR-05 | Supported Linux distributions and versions (desktop and monitored machines). | Open (Q-01) |
| TR-06 | Application updates and distribution method. | Decided: install script and `ssh-panel-update` (TD-022) |

## User experience requirements (UX)

| ID | Requirement | Status |
|---|---|---|
| UX-01 | Dark visual theme. | Confirmed |
| UX-02 | Modern, polished desktop interface. | Confirmed |
| UX-03 | Destructive actions (kill process, stop service, etc.) require confirmation. | Confirmed |
| UX-04 | Can be minimized to the system tray (notification-area icons at the bottom right of the Linux desktop), if possible. | Proposed (N-004) |

## Change history

- 2026-11-28: Initial requirements captured from developer notes.
- 2026-11-28: UX-04 system tray added from note N-004.
