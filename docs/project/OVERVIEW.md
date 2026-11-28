# Project Overview

**Status:** Approved project concept. Architecture research and planning required before implementation.
**Source:** Developer notes, "Server Monitoring & Management Application" (processed 2026-11-28, see [`../_notes_processed.md`](../_notes_processed.md)).

## What it is

ssh-panel is a standalone desktop GUI application, written in Python, for monitoring and managing multiple Linux machines from one central interface.

## Problem it solves

Today each machine has to be checked by manually opening separate SSH sessions. ssh-panel should make it easy to see which machines are healthy, identify resource problems, investigate processes, inspect services, and execute commands without doing that.

> "The application should eventually feel like a centralized control panel for all my machines." (developer notes)

## Intended users

The project owner, monitoring their own machines. Multi-user or team use has not been requested (TBD).

## Initial machines

| Machine | How it is reached | Notes |
|---|---|---|
| Primary desktop PC | Local (direct system interfaces, no SSH to itself) | The machine running ssh-panel |
| TV-PC | SSH (`ssh tvpc` alias on the developer's machine) | Remote |
| Remote server | SSH (`ssh server` alias on the developer's machine) | Remote |

Additional machines must be addable without architectural changes. See [`../testing/TEST_ENVIRONMENT.md`](../testing/TEST_ENVIRONMENT.md) for the development test targets.

## Major capabilities (planned)

None of these exist yet. Detailed, identified requirements are in [`REQUIREMENTS.md`](REQUIREMENTS.md).

1. **Dashboard:** all machines at once in an overview, plus a tabbed per-machine layout and detailed machine views.
2. **Resource monitoring:** CPU, memory, storage, network, uptime, load, process count, OS/kernel, connection status.
3. **Process monitoring:** sortable process list, explicit process termination.
4. **SSH connection management:** add/edit/remove machines, key-based auth, host fingerprint verification, built-in SSH setup guide.
5. **Integrated console:** embedded terminals (SSH for remote, local shell for local), multiple sessions, external terminal option.
6. **System management (to investigate):** services, logs, custom and saved commands.
7. **Historical monitoring and alerts (to investigate):** local metric history, graphs, thresholds, connect/disconnect notifications.

## Overall direction and design goals

- Prioritize **reliability, security, low resource consumption, and ease of use**.
- Keep the architecture **modular and extensible** so additional monitoring capabilities and management features are easy to add later.
- **Agentless initially:** remote machines are monitored over SSH with standard Linux utilities; an optional lightweight agent may come later.
- **Read-only by default:** management and command execution are separate, explicit operations.
- Dark visual theme; modern, polished desktop interface.

## Related documents

- [`SCOPE.md`](SCOPE.md): what is in and out of scope
- [`../architecture/OVERVIEW.md`](../architecture/OVERVIEW.md): planned architecture
- [`../development/MASTER_ROADMAP.md`](../development/MASTER_ROADMAP.md): planned work
