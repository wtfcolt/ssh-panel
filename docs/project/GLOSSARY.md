# Glossary

Use these terms consistently in code and documentation.

| Term | Definition |
|---|---|
| **Machine** | A Linux computer configured in ssh-panel for monitoring. Preferred over "host", "server", or "node" in user-facing text. (The developer notes also call displayed machines "nodes".) |
| **Local machine** | The machine running ssh-panel. Monitored directly through local system interfaces, never over SSH to itself. |
| **Remote machine** | Any configured machine other than the local one. Monitored over SSH. |
| **Machine configuration** | The saved settings for a machine: display name, hostname/IP, SSH port, SSH username, private-key location. Never contains a password. |
| **Agentless** | Monitoring that needs no software installed on the monitored machine; metrics are gathered over SSH with standard Linux utilities. |
| **Agent** | A possible future lightweight program on a remote machine that reports metrics. Not part of the initial design. |
| **Collector** | Planned component that gathers metrics from one machine (local or SSH-based). Working term, see architecture overview. |
| **Metrics** | Numeric system measurements: CPU, memory, disk, network, load, uptime, process count. |
| **System information** | Mostly static facts: CPU model, OS, kernel. |
| **Polling interval** | How often metrics are collected from a machine. |
| **Retention** | How long historical metrics are kept locally. |
| **Last-known metrics** | The most recent metrics shown for a machine that is currently unreachable. |
| **Connection status** | Whether a machine is connected, connecting/reconnecting, or disconnected. |
| **Overview dashboard** | The view showing all machines at once. |
| **Machine view** | The dedicated (tabbed) or detailed view for a single machine. |
| **Management operation** | Any action that changes state on a machine (terminate a process, restart a service, run a command). Always explicit; destructive ones need confirmation. |
| **Saved command** | A reusable command shortcut the user stores for running on machines. |
| **Embedded terminal** | A terminal session displayed inside the ssh-panel window. |
| **External terminal** | The user's own terminal application, launched by ssh-panel and connected to a machine. |
| **Host fingerprint** | The SSH server's host key fingerprint, verified to prevent connecting to an impersonated machine. |
| **Inbox** | [`docs/_notes_from_dev.md`](../_notes_from_dev.md), where the developer leaves notes for Claude. |
