# Active Task

## PHASE-01 Foundation (started 2026-11-28)

- **Objective:** Research the core stack, get the architecture approved, set up the project.
- **Roadmap:** RES-01..04, FND-01..05.
- **Completed:** RES-01..04; FND-01 (approved by owner 2026-11-28); FND-02, FND-03, FND-04; FND-05 implemented.
- **Remaining:** verify FND-05 against `server` and `tvpc` on the developer desktop (cloud sessions cannot reach them).
- **Files:** `pyproject.toml`, `src/ssh_panel/{app.py,config/,connections/,ui/}`, `tests/` (`sshserver.py` is the in-process SSH test server).
- **Tests:** `.venv/bin/pytest`: 33 passed, 1 skipped (the optional real-sshd test). With a local OpenSSH sshd and `SSH_PANEL_TEST_HOST=testbox`, the real-sshd test passed. ruff check and format clean.
- **Not verified:** real desktop display; `server`/`tvpc`; the owner's real `~/.ssh/config` with asyncssh.

## Exact next action

1. On the developer desktop: `SSH_PANEL_TEST_HOST=server .venv/bin/pytest -m sshd`, then `tvpc`. If both pass, mark FND-05 and M-1 Completed.
2. Start PHASE-02 with the worker thread and `MonitorService` (TD-015) plus MON-01 local collector and shared `/proc` parsers (RES-02), then MON-02.
