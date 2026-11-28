# ssh-panel

A Python desktop application for monitoring and managing multiple Linux machines from one central interface: the local machine directly, and remote machines over SSH with nothing installed on them.

**Status:** early development. Live monitoring works: an overview of all machines plus a detailed tab per machine. History graphs and embedded terminals are implemented and being verified. Management and alerts come in later phases. See [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md).

## Running from source

Needs Linux with Python 3.11+ (glibc 2.34+ for the PySide6 wheels). On Ubuntu, Debian and Linux Mint, install the venv module and Qt's X11 cursor library first: `sudo apt install python3-venv libxcb-cursor0` (without `libxcb-cursor0`, Qt 6.5+ cannot load its X11 plugin and the window does not open).

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/ssh-panel            # or: .venv/bin/python -m ssh_panel
.venv/bin/pytest               # tests (no display or SSH server needed)
.venv/bin/ruff check src tests
```

Add machines with **Machines → Manage machines** (Ctrl+M). A remote machine can be just an `~/.ssh/config` alias such as `server`. They are stored in `~/.config/ssh-panel/machines.json` (never passwords or passphrases), which looks like:

```json
{"version": 1, "machines": [
  {"name": "This computer", "kind": "local", "id": "local"},
  {"name": "Server", "host": "server"},
  {"name": "TV-PC", "host": "tvpc"}
]}
```

Each machine tab has **History** graphs (last hour to last year) and **Open terminal** / **External terminal** buttons; all terminals live in the **Terminals** tab (Ctrl+T), where Ctrl+Shift+C/V copy and paste. **Machines → Settings** (Ctrl+,) sets the poll interval (default 2 s), how long history is kept (every sample 24 h, then 1-minute averages 30 days and 15-minute averages a year), and the external terminal command. History is stored in `~/.local/share/ssh-panel/history.sqlite3`, settings in `~/.config/ssh-panel/settings.json`.

## Planned capabilities

Overview dashboard and per-machine views (CPU, memory, storage, network, uptime, load, processes, OS/kernel, connection status), process list and termination, key-based SSH connection management, embedded and external terminals, local metric history and graphs, and (pending research) service/log management and alerts. Details: [`docs/project/OVERVIEW.md`](docs/project/OVERVIEW.md).

## Repository layout

| Path | Contents |
|---|---|
| `CLAUDE.md` | Working instructions for Claude sessions |
| `docs/` | All project documentation ([index](docs/README.md)) |
| `src/ssh_panel/` | Application: `config/`, `connections/`, `ui/` (more components arrive per phase) |
| `tests/` | pytest suite, including an in-process SSH test server |
| `pyproject.toml` | Dependencies, entry point, pytest and ruff settings |

## Where to find things

- **Status and next steps:** [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md)
- **Roadmap:** [`docs/development/MASTER_ROADMAP.md`](docs/development/MASTER_ROADMAP.md)
- **Requirements:** [`docs/project/REQUIREMENTS.md`](docs/project/REQUIREMENTS.md)

## Leaving notes for development

Add ideas, requests, corrections, and questions under the **Notes** heading in [`docs/_notes_from_dev.md`](docs/_notes_from_dev.md). Each session reviews the inbox, folds notes into the right documents, and moves them to [`docs/_notes_processed.md`](docs/_notes_processed.md). Items that need your decision stay in the inbox marked **NEEDS MY INPUT**. Adding a note does not by itself authorize implementation.

## How Claude works here

See [`CLAUDE.md`](CLAUDE.md): read the status and inbox first, research before deciding, keep docs in sync with reality, and never treat a roadmap entry as permission to build it.
