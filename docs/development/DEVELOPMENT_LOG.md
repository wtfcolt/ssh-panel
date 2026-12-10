# Development Log

Chronological technical history. Newest first. Keep entries concise.

## 2026-12-10 — Command terminal tabs (MGMT-08)

- The owner approved N-009. Commands uses one Run action, and each confirmed custom or saved command opens a new QTermWidget session in the pane. Finished tabs keep their output and exit status.
- Qt tests exercised concurrent local tabs, interactive input, output after exit, and cleanup when closing a running tab. A loopback test exercised system SSH against the in-process server.
- Archived Q-02 using the existing FND-01 approval of the batched SSH collector.

## 2026-12-10 — Two-pane Files tab

- The local file model and the remote directory listing sit side by side. Each pane has a parent-directory button. Dropping files onto a folder uses that folder as the destination. Double-clicking a file uses the directory open in the opposite pane.
- Each machine runs one queued transfer at a time. The queue captures the source and destination when a file is added, so navigating during a transfer does not change the pending work. The Qt integration test uses an in-process SFTP server and verifies both directions and no-overwrite behavior.

## 2026-12-10 — Developer notes N-005 to N-008

- Commands now stream combined output with the existing display limit and preserve output when a command fails or times out.
- Overview cards open the machine tab on a single click. History adds 15- and 30-minute ranges and filters stale disk results after a range switch.
- The Files tab uses AsyncSSH's SFTP client on a separate channel. Transfers stage files and preserve existing destinations. [AsyncSSH API documentation](https://asyncssh.readthedocs.io/en/stable/api.html)
- The full suite passed with 123 tests passed and 3 skipped. Ruff passed. Automated checks covered Overview navigation, shorter history ranges, live local and SSH command output, and the SFTP Files tab against an in-process server.

## 2026-11-28: Phase 7 packaging (RES-07, PKG-01/02)

- **Trigger:** owner: "move on to the next phase"; chose "Install script (recommended)" after RES-07.
- **Research:** pyside6-qtermwidget pulls the full PySide6 (~650 MB installed); a PyInstaller one-folder bundle was 209 MB and worked (embedded terminal, local polling) but each update would re-download it; Flatpak/Snap sandboxes conflict with ssh and terminals.
- **Work:** `scripts/install.sh` (user venv, launcher, `ssh-panel-update`, menu entry, SVG icon; no root, no pip timeout), `scripts/uninstall.sh` (keeps data unless `--all`), Help → Update (runs the update in an embedded terminal) and Help → About, version 0.1.0 single-sourced, `setDesktopFileName`. Install, re-run (no downloads), update from a git remote (0.1.0 → 0.1.1) and uninstall tested in the cloud.
- **Desktop:** installed with the script (cached Qt wheels, no download); menu entry validated; installed app started offscreen; 121 passed. Fixes from that run: one main menu category only (desktop-file-validate hint), asyncssh INFO logging lowered to WARNING (one line per poll). `ssh-panel-update` then ran on the desktop: fast-forward 15ac6c7..687e878, no downloads, desktop entry validates cleanly. Owner opened it from the menu: "it looks good". M-7 Completed; all phases done.

## 2026-11-28: Phase 5 management and Phase 6 alerts

- **Trigger:** owner: "lets queue both phases up"; plan, Q-05, Q-07, Q-08, Q-11 approved on one decision card ("Approve as described").
- **Management (MGMT-01..04, TD-020):** `MonitorService.run_script` runs a one-off `sh -s` on the machine's existing connection (local: subprocess in a new session, so sudo can never prompt). `management/commands.py` builds kill/systemctl/journalctl scripts (PIDs > 1 and unit names validated, `--no-ask-password`, never sudo) and parses results; permission errors offer `sudo …` in an embedded one-off terminal session. UI: End process (TERM, then offer KILL), Services, Logs, Commands tabs; saved commands in settings.
- **Alerts and polish (ALRT-01..07, TD-021):** pure `AlertEngine` on existing snapshots (no extra remote load); tray icon with status colour, close-to-tray, notifications via the tray or `notify-send`; read-only connection check on its own connection; card reorder/hide saved in settings; backup export/import validated before replacing anything; GPL-3.0 `LICENSE`.
- **Bugs found by tests:** a killed but unreaped child is a zombie and still answers `kill -0` (now read from `/proc/PID/stat`); `exit` inside a terminal command skipped the exit-status line (now a subshell); a CPU-high start time of 0 was treated as unset; a `QCoreApplication` fixture broke widget tests depending on order; `systemd` installed but not running listed every service as "not loaded" (now a clear message).
- **Testing:** 117 passed, 4 skipped (cloud), including real local kills (TERM, ignored TERM then KILL), commands and kills over the in-process SSH server, and UI flows with a fake transport. Headless screenshots checked. Not yet run on the developer desktop or against `server`/`tvpc`.
- **Developer desktop (same day):** 118 passed, 3 skipped; `-m sshd` 3 passed on `server` (293 services, 34 running, 1 failed; journal readable) and on `tvpc` (254 services, 32 running, 1 failed); connection check all OK on both (key login, monitoring sections, management tools present); ruff clean. Read-only on both machines (owner decision). Owner then checked the app: "looks good". M-5 and M-6 Completed.

## 2026-11-28: Phase 3 history and Phase 4 terminal

- **Trigger:** owner: "go ahead with phase 3 and phase 4"; Q-03/Q-04 answered "2s poll, 1 day full, 1 year".
- **Terminal (TERM-01..04):** QTermWidget sessions run the user's shell locally or `ssh [-p] [-l] [-i] -- host` (system ssh, TD-013); Terminals tab with tabs, split, Ctrl+Shift+C/V, 10,000-line scrollback, a Reconnect page when the session ends; external terminal via a setting or the first found of x-terminal-emulator, gnome-terminal and others. PySide6 pinned to 6.11.2 (RISK-05).
- **History (HIST-01..04):** RES-05 measured SQLite (see TD-019). `HistoryStore` writes on its own thread; rollups and retention every 60 s; queries pick the finest tier that covers the window and thin to about 600 points. History tab charts CPU, memory, network and disk for 1 h to 1 y, refreshing every 10 s while visible; offline machines show last-known values marked "not live". Settings dialog for poll interval, retention and external terminal; the poll interval applies without restart.
- **Fixes found while testing:** an unwritable data directory raised OSError past the store (now history is disabled with a message); disk usage points, 15 min apart, were treated as gaps and not drawn; the last time label on charts was clipped.
- **Testing:** 75 passed, 2 skipped (cloud), including an end-to-end test from live local polling to the History tab and an SSH terminal session to a local sshd. Headless screenshots checked.
- **Developer desktop (same day):** after `pip install -e '.[dev]'` (PySide6 6.12.0 to 6.11.2, pyside6-qtermwidget 0.6.6.11.2; slow link, first attempt stalled): 75 passed, 2 skipped; `-m sshd` 2 passed on `server` (Ubuntu 26.04.1, disks /, /boot/efi, /mnt/backup) and on `tvpc` (Mint 22.3), including the offscreen SSH terminal session (`uname -s; exit`); ruff clean. Read-only on the remotes. Owner then checked the History and Terminals tabs: "it all looks good". M-3 and M-4 Completed.

## 2026-11-28: Phase 2 live monitoring (MON-01..09)

- **Trigger:** owner: "lets move on to phase 2 then".
- **Work:** shared parsers for /proc/stat, meminfo, loadavg, uptime, net/dev, df (typed and BusyBox), mounts, os-release, cpuinfo (x86 and ARM), ps; read-only poll/static scripts; LocalCollector (in-process, statvfs in a thread) and SSHCollector; MonitorService with one asyncio task per machine, backoff reconnect, needs-action states; dashboard cards, per-machine tabs (system, resources, per-core CPU, storage, network, processes on demand), Manage machines dialog, host-key review (adds to ~/.ssh/known_hosts on accept), passphrase prompt (memory only), SSH setup guide.
- **Decisions within the approved design:** poll interval 2 s (Q-04 proposal); process list refreshed every 3 s only while its tab is visible; last-known values kept and marked "not live" when a machine drops (a first step toward FR-HIST-05).
- **Testing:** 57 passed, 1 skipped (cloud). Hung-machine isolation, unknown-host accept, and reconnect after a dropped connection are covered by service tests. Headless screenshots checked. Not run against `server`/`tvpc` yet.
- **Verified on the developer desktop (same day):** 57 passed; real-machine collector test passed: `server` Ubuntu 26.04.1, i5-12400T x12, disks /, /boot/efi, /mnt/backup, 371 processes; `tvpc` Linux Mint 22.3, Ryzen 5 3500U x8, disks /, /boot/efi, 285 processes; no missing sections. GUI not yet checked by the owner.

## 2026-11-28: Verification on the developer desktop

- On Linux Mint 22.3 / Python 3.12.3: needed `python3.12-venv` (installed by owner). 36 passed, 1 skipped; `SSH_PANEL_TEST_HOST=server` and `=tvpc` real-sshd tests passed. Read-only; nothing changed on the remotes.
- Window on X11 failed: Qt 6.5+ needs `libxcb-cursor0` for the xcb plugin. Added to README prerequisites. Offscreen run fine.
- FND-05 marked Completed.
- After the owner installed `libxcb-cursor0`, `ssh-panel` opened a 1100x700 window on X11 for 5 s with no plugin errors. One portal warning (app ID registration), harmless. M-1 marked Completed.
- Incident: taking a window screenshot with `gnome-screenshot -w` crashed Cinnamon (fallback mode). Not caused by ssh-panel, which had already exited. Rule added to TEST_ENVIRONMENT.

## 2026-11-28: Host keys saved to ~/.ssh/known_hosts (Q-06)

- Owner chose to share `~/.ssh/known_hosts` with their own ssh. `HostKeyStore` now appends accepted keys there, hashed (`|1|salt|hmac`); a test confirms `ssh-keygen -F` finds the entry. The unreleased ssh-panel-only known_hosts file was removed. 36 tests pass.

## 2026-11-28: Inbox note N-004 (system tray)

- Found an uncommitted note in the developer's local inbox (tray icon). Recorded as N-004: UX-04 and ALRT-07, awaiting approval.

## 2026-11-28: Phase 1 foundation code (FND-02..05)

- **Trigger:** Owner approved the architecture ("Approve, start building" on the decision card).
- **Work completed:** `pyproject.toml` (PySide6-Essentials <6.13, asyncssh[bcrypt], dev: pytest, ruff), `.gitignore`, `src/ssh_panel` with `config/` (Machine model, JSON store, XDG paths), `connections/` (SSHConnection, HostKeyStore, errors, Backoff, keep_connected), `ui/` (dark theme, placeholder main window), `app.py`; `tests/` with an in-process asyncssh test server.
- **Findings:**
  - asyncssh needs the `bcrypt` extra to open passphrase-protected OpenSSH keys; without it, encrypted keys fail (`KeyExportError`/`KeyImportError`). Added to dependencies.
  - A wrong passphrase raises `KeyEncryptionError`, distinct from a missing one (`KeyImportError`); both map to `PassphraseRequired`.
  - Passing a callable as `known_hosts` keeps verification on and reveals whether a failure means unknown host or changed key.
- **Decision within the approved design:** keys accepted in the app go to ssh-panel's own `~/.config/ssh-panel/known_hosts`, not `~/.ssh/known_hosts`, until the owner answers Q-06.
- **Testing:** 33 passed, 1 skipped; real-sshd test passed against a local OpenSSH sshd in the cloud container. App launched headless and stayed running; screenshot checked. Not run against `server`/`tvpc`.

## 2026-11-28: Phase 1 research and architecture proposal

- **Objective:** Owner said "lets get started on this" after the docs landed; started PHASE-01 with the authorized research (RES-01..04) and the FND-01 proposal. Implementation (FND-02..05) not started because it is Awaiting Approval.
- **Inbox:** no new notes or answers since the last session.
- **Work completed:** RES-01..04 research documents; architecture proposal in `architecture/OVERVIEW.md`; ADR 0001; TD-007 updated, TD-012..018 added (Proposed); risks RISK-05..07; inbox Q-01/Q-02/Q-06 updated with findings, Q-11 and Q-12 added; roadmap, status, active task updated.
- **Experiments (cloud container, Ubuntu 24.04, Python 3.13):** local OpenSSH sshd on 127.0.0.1:2222 reached via a `~/.ssh/config` alias. asyncssh: alias, known_hosts, agent, passphrase key, unknown-host refusal, connect and command timeouts all behaved as expected; `known_hosts=[]` disables verification (RISK-07). Poll timing: asyncssh 14 ms, ssh ControlMaster 18 ms, new ssh 238 ms. Collection script about 12 ms CPU and 4.2 KB per poll. pyside6-qtermwidget created a terminal running `/bin/sh` offscreen; it downgraded PySide6 to 6.11.2.
- **Not tested:** anything against `server`/`tvpc`; GUI on a real display.
- **Outstanding:** owner approval (Q-12), Q-11, Q-06, Q-01.

## 2026-11-28: Process developer notes into documentation

- **Objective:** Organize the repository's documentation from `docs/_notes_from_dev.md`. Documentation and planning only; no code.
- **Starting state:** Repository contained only `docs/_notes_from_dev.md` (commits `6126588` "docs", `34d5426` "more notes"). Working tree clean.
- **Work completed:**
  - Created root `README.md`, `CLAUDE.md`, and `docs/README.md`.
  - Created project docs (overview, requirements with IDs, scope, glossary), architecture overview (planned only) and technical decisions TD-001..011, test environment, research index, roadmap, milestones, status, active task, changelog, known issues.
  - Moved processed notes to `docs/_notes_processed.md`; left open questions in the inbox marked NEEDS MY INPUT.
- **Decisions:** Kept existing inbox location and the inbox header's file names (TD-011, proposed; Q-10).
- **Not done (out of scope):** `.gitignore`, `src/`, `tests/`, tooling, dependency installs. These belong to FND-02 after architecture approval.
- **Testing:** Not applicable. Manual review of links and consistency.
- **Outstanding:** Owner input on Q-01..Q-10; Phase 1 research.
