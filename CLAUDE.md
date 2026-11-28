# CLAUDE.md

Instructions for Claude working in this repository. This file explains the rules and points to the documentation; it does not duplicate it.

**Project:** ssh-panel, a Python/PySide6 Linux desktop app to monitor and manage Linux machines: the local machine directly, remote machines over SSH, agentless. Phase 1 foundation code exists (config, SSH connection core, app skeleton); see `docs/CURRENT_STATUS.md` and [`docs/project/OVERVIEW.md`](docs/project/OVERVIEW.md).

## Session start

1. Read this file, then [`docs/README.md`](docs/README.md).
2. Read [`docs/CURRENT_STATUS.md`](docs/CURRENT_STATUS.md) and [`docs/development/ACTIVE_TASK.md`](docs/development/ACTIVE_TASK.md).
3. Check `git status` and recent history.
4. Check the inbox [`docs/_notes_from_dev.md`](docs/_notes_from_dev.md) for new notes and for answers to NEEDS MY INPUT items. Process them (below) before other roadmap work.
5. Read the relevant roadmap section and docs for the task. Don't reread everything.
6. If ACTIVE_TASK has unfinished work, verify its real state before continuing from the next step.

## Inbox workflow

The inbox header in `docs/_notes_from_dev.md` contains the developer's full rules; follow them. In short:

- Read each note fully, find affected docs, check for conflicts with existing decisions, and record conflicts instead of silently picking a direction.
- Classify: idea, research task, approved decision, or approved implementation task. **A note is not authorization to implement** unless it explicitly says so.
- Update the right documents (see the table in `docs/README.md`). Preserve the developer's wording and intent.
- Move fully processed notes to [`docs/_notes_processed.md`](docs/_notes_processed.md) with date, interpretation, docs updated, and disposition.
- Leave items needing a decision in the inbox under **NEEDS MY INPUT**, with what's needed, why it matters, and any recommendation.
- Report what was processed at the end.

## Roadmap conventions

- [`docs/development/MASTER_ROADMAP.md`](docs/development/MASTER_ROADMAP.md) uses IDs (`PHASE-NN`, `RES-NN`, `FND-NN`, `MON-NN`, ...) and statuses: Not Started, In Progress, Blocked, Awaiting Approval, Awaiting Clarification, Completed, Deferred.
- Research tasks are authorized. Implementation tasks marked Awaiting Approval are **not** to be started until the owner approves.
- Never mark anything Completed without verification. Keep `CURRENT_STATUS.md` consistent with the roadmap.

## Research first

For significant technical choices (GUI framework, SSH approach, terminal widget, storage, packaging): research before implementing, prefer official docs and primary sources, never cite sources you didn't read, and save findings to `docs/research/RES-NN-topic.md`. Record decisions in `docs/architecture/TECHNICAL_DECISIONS.md`. Don't reopen approved decisions without new evidence.

## Project rules that affect every change

- Never store SSH passwords; key auth, SSH agent, passphrase keys, host fingerprint verification.
- Monitoring is read-only. Management actions are separate, explicit, and confirmed when destructive.
- Never run commands with elevated privileges automatically.
- One machine failing must never affect others or freeze the UI.
- Keep components separate: configuration, connections, monitoring/collectors, history, terminal, management, alerts, UI.
- Low resource use on the desktop and on monitored machines.

## Development practices

Work incrementally; inspect before modifying; keep changes to the task; avoid unnecessary dependencies, abstractions, and rewrites; record out-of-scope findings in the roadmap or KNOWN_ISSUES instead of expanding the task. When something fails, find the real cause and document unresolved problems rather than papering over them.

## Testing

Run `.venv/bin/pytest` (setup in `README.md`); run `.venv/bin/ruff check src tests` before committing. Test machines: localhost, `ssh server`, `ssh tvpc` (aliases on the developer's desktop only; unreachable from cloud sessions). Do not run management actions against `server` or `tvpc` without explicit approval. Report results precisely: implemented, built, passed automated tests, manually verified, not tested, or known broken. Details: [`docs/testing/TEST_ENVIRONMENT.md`](docs/testing/TEST_ENVIRONMENT.md).

## Git

- Review `git status` and the diff before committing; include only related changes; never commit secrets, `.env` files, or generated files.
- Commit at meaningful checkpoints with messages that describe the change.
- **Work directly on `main`** and merge/push there (owner preference, 2026-11-28). Use a separate branch only for a huge undertaking and only when the owner asks for one.
- Push only when the owner asks. Never force-push or rewrite shared history without explicit permission.

## Session end and handoff

1. Update affected docs, roadmap statuses, `CURRENT_STATUS.md`, and `ACTIVE_TASK.md` (exact next step, unverified work, files involved).
2. Add a `DEVELOPMENT_LOG.md` entry; update `CHANGELOG.md` for user-visible changes; record new issues.
3. Process eligible inbox notes and list open questions.
4. If nearing a context or usage limit, stop at a safe point and do the above first.
