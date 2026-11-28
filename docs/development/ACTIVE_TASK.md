# Active Task

## PHASE-01 Foundation (started 2026-11-28)

- **Objective:** Research the core stack, propose the architecture, then (after approval) set up the project.
- **Roadmap:** RES-01..04, FND-01..05.
- **Completed:**
  - RES-01..04 research docs in `docs/research/`, with experiments in a cloud container (local OpenSSH sshd, asyncssh 2.24.2, PySide6 6.12.0 / 6.11.2, pyside6-qtermwidget 0.6.6.11.2, termqt 1.1).
  - FND-01 proposal: `docs/architecture/OVERVIEW.md` (Proposed architecture), `docs/architecture/decisions/0001-core-stack-and-architecture.md`, TD-012..018.
- **Blocked on:** owner approval of FND-01 (inbox Q-12). Also open: Q-11 license, Q-06 known_hosts writing, Q-01 distros.
- **Not verified:** nothing was run against `server` or `tvpc` (unreachable from the cloud). Real `~/.ssh/config` compatibility with asyncssh, Wayland terminal behaviour, and remote cost on real machines remain to check on the developer desktop.
- **Experiment scripts:** not committed (scratch only). The key measurements are recorded in the research docs.

## Exact next action

When Q-12 is approved: FND-02. Create `pyproject.toml` (Python 3.11+, deps PySide6 pinned to the pyside6-qtermwidget version, asyncssh), `src/ssh_panel/` layout from `architecture/OVERVIEW.md`, `.gitignore`, ruff config, and an `app.py` that opens an empty dark window; verify with `QT_QPA_PLATFORM=offscreen`. Then FND-04 (pytest), FND-03, FND-05.
