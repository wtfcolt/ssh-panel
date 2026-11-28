# ssh-panel

A Python desktop application for monitoring and managing multiple Linux machines from one central interface: the local machine directly, and remote machines over SSH with nothing installed on them.

**Status:** planning. The concept is approved and documented; no application code exists yet. See [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md).

## Planned capabilities

Overview dashboard and per-machine views (CPU, memory, storage, network, uptime, load, processes, OS/kernel, connection status), process list and termination, key-based SSH connection management, embedded and external terminals, local metric history and graphs, and (pending research) service/log management and alerts. Details: [`docs/project/OVERVIEW.md`](docs/project/OVERVIEW.md).

## Repository layout

| Path | Contents |
|---|---|
| `CLAUDE.md` | Working instructions for Claude sessions |
| `docs/` | All project documentation ([index](docs/README.md)) |

Source, tests, and tooling directories will be added during project setup (roadmap task FND-02).

## Where to find things

- **Status and next steps:** [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md)
- **Roadmap:** [`docs/development/MASTER_ROADMAP.md`](docs/development/MASTER_ROADMAP.md)
- **Requirements:** [`docs/project/REQUIREMENTS.md`](docs/project/REQUIREMENTS.md)

## Leaving notes for development

Add ideas, requests, corrections, and questions under the **Notes** heading in [`docs/_notes_from_dev.md`](docs/_notes_from_dev.md). Each session reviews the inbox, folds notes into the right documents, and moves them to [`docs/_notes_processed.md`](docs/_notes_processed.md). Items that need your decision stay in the inbox marked **NEEDS MY INPUT**. Adding a note does not by itself authorize implementation.

## How Claude works here

See [`CLAUDE.md`](CLAUDE.md): read the status and inbox first, research before deciding, keep docs in sync with reality, and never treat a roadmap entry as permission to build it.
