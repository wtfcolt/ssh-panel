# Development Log

Chronological technical history. Newest first. Keep entries concise.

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
