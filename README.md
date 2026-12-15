# ssh-panel

A Python desktop application for monitoring and managing multiple Linux machines from one central interface: the local machine directly, and remote machines over SSH with nothing installed on them.

**Status:** early development. Live monitoring works: an overview of all machines plus a detailed tab per machine. History graphs and embedded terminals work. Management (processes, services, logs, commands) and alerts are implemented and being verified. See [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md).

## Installing

On Ubuntu, Debian or Linux Mint, once: `sudo apt install git python3-venv libxcb-cursor0`. Then:

```sh
git clone https://github.com/wtfcolt/ssh-panel.git
cd ssh-panel
./scripts/install.sh
```

This installs ssh-panel for your user only (no root): a menu entry (System Tools → ssh-panel), the `ssh-panel` command, and `ssh-panel-update`. The first install downloads Qt (about 250 MB); updates (`ssh-panel-update`, or **Help → Update ssh-panel…**) only fetch the changed code, and Qt only when its version changes. `./scripts/uninstall.sh` removes the program and keeps your machines, settings and history (`--all` removes those too).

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

Click an **Overview** card to open that machine's tab. **History** has graph ranges from the last 15 minutes to the last year. Each machine tab offers **Open terminal** and **External terminal**. Embedded sessions live in **Terminals** (Ctrl+T), where Ctrl+Shift+C/V copy and paste. **Machines → Settings** (Ctrl+,) sets the poll interval (default 2 s), how long history is kept (every sample 24 h, then 1-minute averages 30 days and 15-minute averages a year), and the external terminal command. History is stored in `~/.local/share/ssh-panel/history.sqlite3`, settings in `~/.config/ssh-panel/settings.json`.

Management is in each machine's tab: **End process…** on the Processes tab, and the **Services**, **Logs** and **Commands** tabs. Everything runs as your SSH user and asks before changing anything. When an action needs root, ssh-panel offers to open `sudo …` in a terminal, where you type your password into sudo; it never sees or stores it. **Check connection** runs a read-only, step-by-step test of a machine.

In **Commands**, choose **Run** to open an interactive terminal tab beneath the editor. Each custom or saved command run gets its own tab with live output and scrollback. Its output and exit status remain visible until you close the tab.

ssh-panel has no terminal idle timer. For remote terminals, enable **Keep SSH terminal sessions active** under **Machines → Settings** to send SSH keepalives and disable client-side idle expiry on new connections. Server and shell timeouts still apply.

On a remote machine, **Files** shows local folders on the left and remote folders on the right. Use **..** to go up a directory and double-click folders to open them. Double-click a file to copy it to the directory open on the other side, or select several files and drag them to the opposite pane or onto a destination folder. The queue runs one transfer at a time per machine. You can pause the queue or remove waiting files. The server needs its SFTP subsystem enabled. Transfers preserve existing files at the destination.

Alerts (CPU above 90 % for 5 minutes, memory or any disk above 90 %, offline for over 60 s) appear as desktop notifications and on the overview cards; change them in Settings. Closing the window keeps ssh-panel monitoring in the system tray; use **Quit** to exit. **Machines → Export/Import backup** saves or restores machines and settings (never secrets).

## License

GPL-3.0 (see `LICENSE`), required because the embedded terminal (QTermWidget) is GPL.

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

## Support

If ssh-panel is useful to you, you can support its development on [Ko-fi](https://ko-fi.com/wtfcolt).
