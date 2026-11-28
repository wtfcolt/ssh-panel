# ADR 0001: Core stack and architecture

- **Status:** Proposed (awaiting owner approval, roadmap FND-01)
- **Date:** 2026-11-28
- **Decisions:** TD-007, TD-012..TD-018

## Context

ssh-panel must monitor the local machine directly and remote machines over agentless SSH, keep one failing machine from affecting others or the UI, provide embedded terminals, and use little CPU on both ends. Research RES-01..04 evaluated the GUI framework, SSH approach, metric collection, and terminal widget, with measurements against a real OpenSSH server in a cloud container.

## Decision (proposed)

1. PySide6 GUI, Fusion style with a dark palette, Python 3.11+.
2. asyncssh for monitoring and management commands, one persistent connection per remote machine, inside a single asyncio worker thread with one task per machine. Snapshots reach the GUI through queued Qt signals.
3. Per poll, one `sh -s` script reads `/proc` and `df -P`; the local collector reads the same files in-process; both share pure parser functions.
4. Embedded terminals use pyside6-qtermwidget running the local shell, or system `ssh <alias>` for remote machines.
5. Host keys are verified against the user's known_hosts; new hosts need explicit fingerprint acceptance; changed keys are refused.
6. Machines may be defined by ssh-config alias or explicit fields; configuration is JSON under the XDG config directory and contains no secrets.

## Consequences

- Works with the owner's existing `server` and `tvpc` aliases, agent, and known_hosts without re-entering details.
- Two SSH implementations (asyncssh and OpenSSH) read the same config; options asyncssh does not support may behave differently between monitoring and terminal (to check in FND-05).
- PySide6 version is pinned to what pyside6-qtermwidget supports.
- Using QTermWidget makes the application a GPL combined work if distributed; the project license must be GPL-compatible (Q-11).
- Collector protocol allows a future agent collector without changes to UI, history, or alerts.

## Alternatives

paramiko (blocking, thread per connection), system `ssh` with ControlMaster for monitoring, termqt or pyte for the terminal, PyQt6, GTK. See the research documents for why each was not chosen.
