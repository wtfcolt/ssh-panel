# Processed Notes

Historical record of notes moved out of [`_notes_from_dev.md`](_notes_from_dev.md). Concise by design; this is not a roadmap. The original text of each note is preserved verbatim in the appendix at the end (and in git history before commit `34d5426`).

**Dispositions:** Accepted, Approved for implementation, Added to roadmap, Research required, Awaiting clarification, Awaiting approval, Rejected, Duplicate, Already implemented.

---

## N-009 — Command terminal tabs

- **Processed** 2026-12-10
- **Original request** “the bottom part of the commands where we see output should be a terminal. when you run a command, it's run in a terminal down there. instead of buttons for 'run' and 'run in terminal', have tabs for each terminal opened by a command so each command has their own terminal down there”
- **Disposition** Approved by the owner and implemented as MGMT-08 on 2026-12-10.
- **Result** One Run action opens a terminal tab per custom or saved command. Sessions accept interactive input and keep the output and exit status visible after they finish. Execution still requires confirmation.
- **Docs updated** [Requirements](project/REQUIREMENTS.md), [Architecture](architecture/OVERVIEW.md#command-terminal-tabs), [Roadmap](development/MASTER_ROADMAP.md), [Status](CURRENT_STATUS.md), [Active task](development/ACTIVE_TASK.md), and [Development log](development/DEVELOPMENT_LOG.md).

## Q-02 — Efficient remote metrics collection

- **Processed** 2026-12-10
- **Original question** “How should remote metrics be retrieved efficiently?”
- **Disposition** Approved with FND-01 on 2026-11-28 and implemented in MON-02.
- **Findings** One batched `sh -s` script per poll over a persistent SSH connection reads `/proc` and `df`. Research measured about 12 ms of remote CPU and 4 KB per poll, or about 0.6% of one core at a 2 s interval. [RES-02](research/RES-02-remote-metrics.md) and [TD-014](architecture/TECHNICAL_DECISIONS.md#td-012-to-td-018-core-stack-and-architecture-approved-2026-11-28-fnd-01) already record the answer.

---

## N-005 to N-008 — Command output, Overview navigation, SFTP, and history ranges

- **Processed** 2026-12-10
- **Original requests**
  - N-005 — “when we run a 'command', have it actually update the bottom text area as it runs, not just when it finishes”
  - N-006 — “clicking on a computer in the overview screen should take you to that computers main tab”
  - N-007 — “lets add an ftp/file transfer to the app. ftp over ssh.”
  - N-008 — “lets add more monitor/history timeframes to select. lets add 30m and 15m”
- **Disposition** Approved in the development session and implemented. The Files tab uses SFTP on the same authenticated SSH connection and requires the server's SFTP subsystem. The 15- and 30-minute ranges use existing history data.
- **Docs updated** [Requirements](project/REQUIREMENTS.md), [Scope](project/SCOPE.md), [Architecture](architecture/OVERVIEW.md), [Roadmap](development/MASTER_ROADMAP.md), [Status](CURRENT_STATUS.md), [Active task](development/ACTIVE_TASK.md), [Changelog](development/CHANGELOG.md), [Development log](development/DEVELOPMENT_LOG.md), and [README](../README.md).

---

## N-001: General software development repository, initial setup

- **Processed:** 2026-11-28
- **Original:** Long template asking for a technology-neutral repository foundation: inspect the repo, directory structure, documentation system (`CURRENT_STATE`, project/architecture/development/research/testing docs), a developer inbox with `DEVELOPER_NOTES.md` and `PROCESSED_NOTES.md`, a master roadmap with IDs and statuses, research-first workflow, `CLAUDE.md` with session start/end and handoff procedures, git, testing, and security practices, and a final report. "This is a foundation and organization task, not a feature-development task." Full text in Appendix A.
- **Interpretation:** Documentation and workflow portions apply now. The repository is no longer technology-neutral (the project is a Python Linux desktop app, N-002), so the template is adapted, not copied.
- **Actions:** Created `CLAUDE.md`, `README.md`, `docs/README.md`, `docs/CURRENT_STATUS.md`, all `docs/project/`, `docs/architecture/`, `docs/development/` documents, `docs/research/README.md`, `docs/testing/TEST_ENVIRONMENT.md`. Git, testing, security, research, and handoff rules folded into `CLAUDE.md`.
- **Conflicts recorded:**
  - Template says root `DEVELOPER_NOTES.md` / `PROCESSED_NOTES.md` and `docs/CURRENT_STATE.md`; the existing inbox header says `docs/_notes_from_dev.md`, `docs/_notes_processed.md`, `CURRENT_STATUS.md`. Kept the existing names (TD-011, proposed). Asked as Q-10.
  - Template says "Do not automatically push without explicit authorization"; this processing task explicitly requested a push, so the push was done for this task only. `CLAUDE.md` keeps the rule.
- **Not done (deliberately):** `.gitignore`, `src/`, `tests/`, `scripts/`, `config/`, `assets/`, tool installation, empty `systems/`, `resources/`, `architecture/decisions/` folders. These are project setup (roadmap FND-02) or would be empty.
- **Roadmap:** DOC-01 (Completed), DOC-03, FND-02, FND-04.
- **Disposition:** Accepted; documentation parts completed; setup parts added to roadmap.

## N-002: Server Monitoring & Management Application

- **Processed:** 2026-11-28
- **Original:** Approved project concept for a standalone desktop GUI app to monitor and manage multiple Linux machines (desktop PC, TV-PC, remote server). Approved decisions table; dashboard, process, SSH, console, system management, history/alerts, and connection-architecture requirements; six-phase suggested roadmap; nine remaining design questions; overall design goals. Full text in Appendix B.
- **Interpretation:** Sections 2 to 7 and 10 are confirmed requirements/decisions. Sections 8 and 9 say "investigate", so they are proposed features pending research. Section 11 phases are a proposed plan and explicitly not implementation authorization. Section 12 questions are open.
- **Actions:**
  - Requirements with IDs: `project/REQUIREMENTS.md` (FR-MACH, FR-DASH, FR-MON, FR-PROC, FR-SSH, FR-TERM, FR-MGMT, FR-HIST, FR-ALRT, NFR, TR, UX).
  - Overview and goals: `project/OVERVIEW.md`; scope: `project/SCOPE.md`; terms: `project/GLOSSARY.md`.
  - Approved decisions TD-001 to TD-010 (TD-007 PySide6 "Preferred"): `architecture/TECHNICAL_DECISIONS.md`. Component split and constraints: `architecture/OVERVIEW.md`.
  - Roadmap PHASE-01 to PHASE-07 with research tasks RES-01 to RES-09: `development/MASTER_ROADMAP.md`, `development/MILESTONES.md`.
  - Section 12 questions: research tasks in the roadmap, decisions as Q-01 to Q-09 in the inbox's NEEDS MY INPUT section.
- **Disposition:** Accepted; added to roadmap; research required; implementation awaiting approval of the Phase 1 architecture.

## N-003: Test machines

- **Processed:** 2026-11-28
- **Original:** "note, you can add localhost for testing, as well as 'ssh server' to connect to my remote server, and 'ssh tvpc' to connect to my tv-pc for nodes to display"
- **Interpretation:** Use localhost, the `server` alias, and the `tvpc` alias as development test machines. They map to the three initial machines in N-002.
- **Actions:** `testing/TEST_ENVIRONMENT.md`, `project/OVERVIEW.md`, `CLAUDE.md`, `CURRENT_STATUS.md`. Noted that aliases exist only on the developer's machine, that cloud sessions can't reach them, and that reading `~/.ssh/config` aliases is an open design point (RES-03).
- **Disposition:** Accepted.

## Q-12: Approve the Phase 1 architecture (FND-01)

- **Processed:** 2026-11-28
- **Original:** Inbox question added 2026-11-28 asking the owner to approve the FND-01 proposal (PySide6, asyncssh for monitoring, system `ssh` in a QTermWidget terminal, batched `/proc` collection, asyncio worker thread, JSON config, host keys from known_hosts).
- **Answer:** Owner chose "Approve, start building" on the decision card in the project thread.
- **Docs updated:** TD-007 and TD-012..018 set to Approved; ADR 0001 Approved; roadmap FND-01 Completed; architecture overview.
- **Disposition:** Approved; FND-02..05 implemented the same day.


## N-004: Minimize to the system tray

- **Processed:** 2026-11-28
- **Original:** "id like it to be able to be minimized to the taskbar icons on the bottom right of linux if possible" (added to the inbox on the developer's desktop; recorded here by Claude).
- **Interpretation:** A feature idea: a system-tray (notification-area) icon so the app can be minimized there. "If possible" means desktop support should be checked first.
- **Docs updated:** `project/REQUIREMENTS.md` (UX-04, Proposed), `development/MASTER_ROADMAP.md` (ALRT-07).
- **Conflicts / dependencies:** Fits Phase 6 with desktop notifications (ALRT-02). Running in the tray implies monitoring continues while the window is hidden, which relates to Q-04 (collect history only while the app runs?).
- **Disposition:** Added to roadmap; awaiting approval (not authorized for implementation yet).

## Q-06: System `ssh` or an SSH library; reading `~/.ssh/config`; where to save accepted host keys

- **Processed:** 2026-11-28
- **Original:** Inbox question from N-002 section 12 ("System ssh executable or a dedicated SSH library for terminals?"), extended after RES-03 with "may ssh-panel append newly accepted host keys to your `~/.ssh/known_hosts`?"
- **Answer:** The architecture approval covered the library question (asyncssh for monitoring, system `ssh` for terminals, `~/.ssh/config` aliases supported). On the host-key question the owner chose "Your ~/.ssh/known_hosts" on a decision card.
- **Docs updated:** TD-016, `connections/hostkeys.py`, architecture overview.
- **Disposition:** Approved and implemented. Accepted keys are appended to `~/.ssh/known_hosts`, hashed like OpenSSH's `HashKnownHosts yes`.
---

# Appendix: original note text (verbatim)

## Q-03 and Q-04: History database; polling interval and retention

- **Processed:** 2026-11-28
- **Original:** Q-03 "What database should store historical metrics locally?" (suggestion SQLite). Q-04 "Default polling interval and retention period?" (suggestion 2 to 5 s, full detail about a day, downsampled about 30 days; only while the app runs or also in the background?).
- **Answer:** After RES-05 the owner chose "2s poll, 1 day full, 1 year" on a decision card that proposed SQLite.
- **Docs updated:** TD-019, RES-05, `config/settings.py` defaults, roadmap HIST-01..04.
- **Disposition:** Approved and implemented: SQLite; 2 s poll; every sample 24 h, 1-minute averages 30 days, 15-minute averages 365 days. Background collection was not asked for, so history is recorded only while the app runs; a background collector would need its own approval.
---

## Q-05, Q-07, Q-11 and the Phase 5/6 feature sets

- **Processed:** 2026-11-28
- **Original:** Q-05 "Should service management use systemd exclusively at first?" (and how privileged actions should work). Q-07 "Alerts: desktop notifications only at first, or other providers too?" Q-11 "Project license". The owner asked to "queue both phases up" (PHASE-05, PHASE-06).
- **Answer:** The owner chose "Approve as described" on a decision card that proposed: MGMT-01..04 and ALRT-01..07; systemd only; actions run as the SSH user, and anything needing root opens `sudo <command>` in an embedded terminal where the owner types the sudo password (the app never handles it); desktop notifications only; default thresholds CPU > 90 % for 5 min, memory > 90 %, any disk > 90 %, plus offline/back-online alerts; tray icon; connection diagnostics; reorder/hide cards; export/import of machines and settings without secrets (also answers Q-08, original below); a final testing pass; GPL-3.0 license. Real-machine tests stay read-only; any stop/kill/restart on `server` or `tvpc` needs a separate yes.
- **Docs updated:** roadmap PHASE-05/06, TD-020, TD-021, KNOWN_ISSUES RISK-06.
- **Disposition:** Approved; implementation authorized. Original question texts:

### Q-08: Should machine configurations and dashboard layouts be exportable / backed up? **NEEDS MY INPUT**
- **Why it matters:** Affects config file format choice early (FND-03). Exports must never include secrets.
- **Suggestion:** Yes, as a plain-text config file you can copy; add explicit export later (ALRT-06).

### Q-05: Should service management use systemd exclusively at first? **NEEDS MY INPUT**
- **Why it matters:** Supporting other init systems multiplies work. Also, start/stop/restart usually needs root, and the app never elevates automatically, so how should privileged actions work (for example, an explicit `sudo` prompt you approve each time, or only what your SSH user may do)?
- **Suggestion:** systemd only at first, if all three machines use it (see Q-01).

### Q-07: Alerts: desktop notifications only at first, or other providers too? **NEEDS MY INPUT**
- **Suggestion:** Desktop notifications only for the first release; list any others you want later (email, phone push, chat).

### Q-11: Project license (new, from RES-04) **NEEDS MY INPUT**
- **Why it matters:** The only mature embedded terminal for PySide6 (QTermWidget) is GPL. Using it makes ssh-panel a GPL program if you ever distribute it. For personal use it changes nothing.
- **Options:** GPL-3.0 for ssh-panel (recommended, keeps QTermWidget), or a permissive license with the weaker pure-Python terminal termqt (LGPL).
- **Suggestion:** GPL-3.0.

---

## Q-09: Updates and distribution

- **Processed:** 2026-11-28
- **Original:** see below. After RES-07 the owner was asked "How should ssh-panel be installed and updated on your desktop?" with options install script (recommended), single-file AppImage, .deb package.
- **Answer:** "Install script (recommended)" on the decision card.
- **Docs updated:** TD-022, RES-07, README (Installing), roadmap PKG-01/02, TR-06.
- **Disposition:** Approved and implemented: `scripts/install.sh` (user-level venv, launcher, menu entry, icon), `ssh-panel-update` and Help → Update.

### Q-09: How should updates and distribution be handled? **NEEDS MY INPUT** (low priority)
- **Suggestion:** Run from source for personal use until M-6, then decide on packaging (RES-07).
- **Research update (RES-07, 2026-11-28):** recommend a user-level install script (venv in `~/.local/share/ssh-panel`, launcher, menu entry; updates via `git pull` without re-downloading Qt). Asked on a decision card.

---

## Appendix A: N-001: General software development repository, initial setup

<details>
<summary>Show original text</summary>

~~~~markdown
# General Software Development Repository — Initial Setup

## Objective

Prepare this repository as a professional, well-organized, long-term software development environment.

This repository may eventually contain any type of project, including:

- Video games.
- Desktop applications.
- Web applications.
- Websites and backend services.
- APIs and integrations.
- Automation tools.
- Mobile applications.
- Libraries and frameworks.
- Databases and data-processing systems.
- Other software projects.

Do not assume a particular programming language, engine, framework, platform, or application type.

Your responsibility during this initial task is to establish the general development infrastructure, documentation system, project tracking, and persistent Claude Code workflow.

The actual project-specific environment, dependencies, architecture, and implementation will be established in subsequent tasks.

**This is a foundation and organization task, not a feature-development task.**

Work autonomously through the setup, inspect your work, and verify everything before reporting completion.

---

# 1. Inspect the Existing Repository

Before making changes, thoroughly inspect the current environment.

Determine:

- Operating system and version.
- Repository location.
- Existing directory structure.
- Whether Git is initialized.
- Current Git branch and working tree status.
- Existing Git remotes.
- Recent commit history.
- Installed development tools and runtimes.
- Existing project files and configuration.
- Existing documentation.
- Existing Claude Code configuration and instructions.
- Any existing project-specific conventions.

Do not assume the repository is empty.

Preserve all existing work.

Do not overwrite, delete, rename, or reorganize existing project files without a clear reason.

If the repository already contains an established structure, adapt the proposed organization to it rather than forcing an unnecessary restructure.

Record relevant environment information in the documentation.

## 1.1 Environment Setup Philosophy

Do not install every possible programming language, framework, runtime, or development tool.

This is a general-purpose repository.

Only install tools that are necessary for the current project or for the general development workflow.

Project-specific dependencies will be established later.

---

# 2. Establish the Repository Structure

Create a clean, scalable directory structure.

Use the following as a starting point, adapting it to the existing repository where appropriate.

```text
project-root/
│
├── CLAUDE.md
├── README.md
├── .gitignore
│
├── DEVELOPER_NOTES.md
├── PROCESSED_NOTES.md
│
├── docs/
│   ├── README.md
│   ├── CURRENT_STATE.md
│   │
│   ├── project/
│   │   ├── OVERVIEW.md
│   │   ├── REQUIREMENTS.md
│   │   ├── SCOPE.md
│   │   └── GLOSSARY.md
│   │
│   ├── architecture/
│   │   ├── OVERVIEW.md
│   │   ├── TECHNICAL_DECISIONS.md
│   │   └── decisions/
│   │
│   ├── development/
│   │   ├── MASTER_ROADMAP.md
│   │   ├── CHANGELOG.md
│   │   ├── DEVELOPMENT_LOG.md
│   │   ├── KNOWN_ISSUES.md
│   │   ├── ACTIVE_TASK.md
│   │   └── MILESTONES.md
│   │
│   ├── systems/
│   │
│   ├── research/
│   │
│   ├── testing/
│   │
│   └── resources/
│
├── assets/
│
├── src/
│
├── tests/
│
├── scripts/
│
└── config/
```

These directories are organizational starting points, not mandatory requirements for every project.

Some projects may not need assets, scripts, tests, or a conventional source directory.

Do not create unnecessary empty directories just to match the template.

Project-specific setup instructions will determine which additional directories are needed.

## 2.1 Directory Responsibilities

Establish clear conventions:

- `docs/`: Project documentation and development records.
- `assets/`: Manually maintained project assets and resources.
- `src/`: Application source code, where appropriate.
- `tests/`: Automated tests and test-related resources.
- `scripts/`: Development, maintenance, build, and automation scripts.
- `config/`: Project-specific configuration where appropriate.

Avoid putting generated files, build outputs, temporary files, or caches alongside manually maintained source files unless the relevant technology requires it.

Create README files explaining the purpose of major directories.

---

# 3. Establish the Documentation System

The documentation system is one of the most important parts of this repository.

It must serve as the persistent source of truth for the project across Claude sessions, development milestones, and future contributors.

Create and populate `docs/README.md` with a complete explanation of the documentation structure and the purpose of each document.

## 3.1 Documentation Responsibilities

### `docs/CURRENT_STATE.md`

A concise snapshot of the actual project state.

Maintain:

- Current project status.
- Current development phase.
- Latest completed milestone.
- Current development priorities.
- Active work.
- Major outstanding issues.
- Important recent changes.
- Next recommended actions.

This document should allow a new Claude session to understand the state of development quickly without reading the entire development history.

Keep it current.

### `docs/project/OVERVIEW.md`

The high-level description of the project.

Document:

- What the project is.
- What problem it solves or what experience it provides.
- Its primary purpose.
- Intended users or audience, if known.
- Major capabilities.
- Overall direction.

Do not invent project details.

Use TBD entries where information has not yet been provided.

### `docs/project/REQUIREMENTS.md`

Track project requirements.

Organize requirements into appropriate categories:

- Functional requirements.
- Non-functional requirements.
- Technical requirements.
- Performance requirements.
- Compatibility requirements.
- Security requirements.
- User experience requirements.

Give requirements stable identifiers when practical so they can be referenced in the roadmap, implementation plans, and tests.

Distinguish confirmed requirements from proposed requirements.

### `docs/project/SCOPE.md`

Document:

- Included functionality.
- Excluded functionality.
- Current development boundaries.
- Planned future capabilities.
- Known limitations.
- Scope changes.

This document helps prevent uncontrolled feature expansion.

### `docs/project/GLOSSARY.md`

Maintain terminology and definitions for project-specific concepts.

Use consistent terminology throughout the codebase and documentation.

### `docs/architecture/OVERVIEW.md`

Document the actual technical architecture.

Include relevant information such as:

- Languages and frameworks.
- Application structure.
- Major components.
- Data flow.
- External services.
- APIs.
- Database architecture.
- Infrastructure.
- Important dependencies.
- Integration points.

Only document architecture that actually exists or has been formally approved.

Clearly distinguish implemented architecture from planned architecture.

### `docs/architecture/TECHNICAL_DECISIONS.md`

Maintain a record of significant technical decisions.

For important decisions, record:

- Decision.
- Date.
- Context.
- Problem being addressed.
- Alternatives considered.
- Selected approach.
- Reasoning.
- Consequences and trade-offs.

For substantial decisions, create individual Architecture Decision Records in `docs/architecture/decisions/`.

Do not repeatedly revisit settled decisions without new evidence or a compelling reason.

### `docs/development/MASTER_ROADMAP.md`

The central development plan.

More detailed requirements are specified in Section 5.

### `docs/development/CHANGELOG.md`

Maintain a user-oriented record of meaningful project changes.

Organize entries by version or milestone when appropriate.

Include:

- Added functionality.
- Changed functionality.
- Fixed issues.
- Removed functionality.
- Important compatibility changes.

Avoid documenting every tiny internal code change.

### `docs/development/DEVELOPMENT_LOG.md`

Maintain a chronological technical development history.

Record meaningful development sessions, including:

- Date.
- Objective.
- Work completed.
- Important files or systems changed.
- Testing performed.
- Decisions made.
- Outstanding work.

Keep entries concise but useful for reconstructing development history.

### `docs/development/KNOWN_ISSUES.md`

Track known problems.

For each issue, include:

- Identifier.
- Description.
- Severity or priority.
- Affected components.
- Reproduction information where available.
- Current status.
- Possible resolution.

Remove or archive resolved issues appropriately rather than allowing stale entries to accumulate.

### `docs/development/ACTIVE_TASK.md`

Maintain the current substantial development task.

Include:

- Task objective.
- Current status.
- Relevant roadmap item.
- Implementation plan.
- Completed steps.
- Remaining steps.
- Files and systems involved.
- Testing performed.
- Blockers.
- Next concrete action.

This document is particularly important when development spans multiple Claude sessions or usage windows.

Update it whenever substantial progress is made.

When no task is active, explicitly state that.

### `docs/development/MILESTONES.md`

Track major development milestones.

Record:

- Milestone identifier and name.
- Goals.
- Scope.
- Completion criteria.
- Completion date.
- Verification results.
- Outstanding issues.

Do not declare milestones complete until their acceptance criteria have been verified.

### `docs/research/`

Store research findings relevant to project development.

Research documents should include:

- Research objective.
- Questions being investigated.
- Findings.
- Sources and references.
- Relevant technical details.
- Conclusions.
- Recommendations.
- Remaining uncertainties.

Distinguish verified facts from assumptions and recommendations.

### `docs/testing/`

Document the testing strategy as it develops.

Include relevant information about:

- Testing frameworks.
- Test organization.
- How to execute tests.
- Automated testing.
- Manual testing.
- Integration testing.
- Performance testing.
- Test coverage expectations.

Do not invent testing infrastructure before determining what the project needs.

### `docs/resources/`

Store useful project references, external documentation links, development resources, and other supporting material.

Avoid duplicating large external documents unnecessarily.

## 3.2 General Documentation Rules

Claude must follow these rules throughout development:

1. Documentation must reflect the actual state of the project.
2. Never claim functionality exists simply because it appears in the roadmap.
3. Update documentation when implementation changes make existing documentation inaccurate.
4. Keep documents concise, organized, and useful.
5. Avoid creating duplicate documentation covering the same subject.
6. Link related documents where appropriate.
7. Use consistent terminology.
8. Record significant decisions and their reasoning.
9. Preserve important historical information.
10. Distinguish between implemented, planned, proposed, and experimental functionality.
11. Do not silently remove requirements or previously approved decisions.
12. Keep the current state document accurate enough to serve as a quick project briefing.

Documentation is part of development, not an optional task to perform only at the end.

---

# 4. Establish the Developer Notes / Inbox System

Create two root-level files:

- `DEVELOPER_NOTES.md`
- `PROCESSED_NOTES.md`

These files establish an ongoing communication channel between project contributors and Claude.

The inbox system must be reliable and must preserve the original intent of submitted notes.

## 4.1 DEVELOPER_NOTES.md

This is the central inbox for new project information.

Contributors can add:

- Feature requests.
- Ideas.
- Bug reports.
- Corrections.
- Design decisions.
- Technical suggestions.
- Research requests.
- Questions.
- Changes to existing requirements.
- Implementation instructions.
- General development observations.

Claude must check this file at the beginning of every development session.

For each new entry:

1. Read the entire entry.
2. Understand its intent.
3. Identify its category.
4. Determine whether it is a new feature, correction, question, research task, or implementation request.
5. Check for conflicts with existing documentation.
6. Identify dependencies and implications.
7. Determine whether additional research is needed.
8. Determine whether clarification or approval is necessary.
9. Update the appropriate documentation when justified.
10. Record the entry in the processed-notes history when its review is complete.

### Important Inbox Rules

Adding an idea does not automatically authorize implementation.

Distinguish between:

- General ideas.
- Proposed features.
- Approved requirements.
- Explicit implementation requests.
- Research requests.
- Questions requiring clarification.
- Corrections to existing functionality.

Do not implement unapproved suggestions merely because they appear in the inbox.

However, an explicit instruction to implement something can constitute authorization, provided it does not conflict with higher-priority project instructions.

Do not unnecessarily interrupt development to ask questions when a reasonable, low-risk interpretation is available.

For important ambiguous decisions, document the uncertainty and request clarification.

## 4.2 PROCESSED_NOTES.md

Maintain a permanent record of reviewed inbox entries.

For every processed entry, record:

- Original note or a faithful reproduction.
- Date processed.
- Claude's interpretation.
- Actions taken.
- Documents updated.
- Roadmap references, where applicable.
- Final disposition.

Possible dispositions:

- Accepted.
- Approved for implementation.
- Added to roadmap.
- Research required.
- Awaiting clarification.
- Awaiting approval.
- Rejected.
- Duplicate.
- Already implemented.

Preserve the original intent.

Never silently delete an inbox entry.

### Processing Rules

- Fully reviewed and resolved entries can be moved from the inbox into the processed history.
- Entries awaiting clarification or approval must remain visible in the inbox.
- Entries requiring research can be recorded as pending research, with the appropriate roadmap or research reference.
- Do not process an entry as completed merely because it has been read.
- Do not lose entries when reorganizing the inbox.

At the end of each development session, provide a summary of inbox activity.

Include:

- New entries reviewed.
- Entries incorporated into documentation.
- Entries added to the roadmap.
- Entries requiring research.
- Entries requiring clarification.
- Entries awaiting approval.
- Entries not processed and why.

---

# 5. Establish the Master Roadmap

Create `docs/development/MASTER_ROADMAP.md`.

This is the central source of truth for planned development work.

The roadmap must be structured, actionable, and maintained throughout the project.

## 5.1 Roadmap Organization

Organize work into:

- Phases.
- Milestones.
- Systems or major components.
- Individual tasks.
- Subtasks where necessary.

Use stable task identifiers where practical.

For example:

- PHASE-01: Project Foundation.
- PHASE-02: Core Architecture.
- SYS-001: Authentication System.
- TASK-001: Implement login functionality.

The exact naming convention can be adapted to the project.

## 5.2 Task Statuses

Use consistent statuses:

- Not Started.
- In Progress.
- Blocked.
- Awaiting Approval.
- Awaiting Clarification.
- Completed.
- Deferred.

Every meaningful task should have:

- Description.
- Purpose.
- Priority where useful.
- Dependencies.
- Completion criteria.
- Current status.

Avoid creating excessively granular tasks that make the roadmap difficult to maintain.

## 5.3 Roadmap Expectations

The roadmap should cover the entire lifecycle of the project as appropriate:

- Project foundation.
- Research and planning.
- Requirements.
- Architecture.
- Core functionality.
- Feature implementation.
- User interface and experience.
- Integrations.
- Testing.
- Performance and optimization.
- Security.
- Documentation.
- Packaging and deployment.
- Maintenance.

Do not invent project-specific features.

Start with the general foundation and leave project-specific phases unpopulated until requirements are known.

## 5.4 Roadmap Maintenance

- Add approved feature requests.
- Update task statuses as work progresses.
- Track dependencies.
- Record blockers.
- Identify tasks requiring research.
- Avoid duplicate tasks.
- Reevaluate priorities when requirements change.
- Keep completed work marked accurately.
- Never mark work complete without verification.

When a task is completed, ensure the associated documentation, testing records, and changelog are updated where appropriate.

The roadmap should always reflect the actual remaining work.

---

# 6. Establish a Research-First Development Workflow

Claude must not blindly implement technical decisions based on assumptions.

When a task involves unfamiliar technologies, complex integrations, external APIs, third-party systems, or significant architectural choices, investigate before implementation.

## 6.1 Research Expectations

Research should be proportional to the task.

For significant technical work:

1. Understand the requirement.
2. Inspect the existing implementation.
3. Review relevant official documentation.
4. Investigate compatibility and dependencies.
5. Evaluate viable approaches.
6. Identify potential limitations.
7. Document important findings.
8. Recommend an approach when a decision is needed.

Prefer:

- Official documentation.
- Official repositories.
- Primary technical sources.
- Maintainer documentation.
- Reputable technical references.

Use community discussions as supplementary evidence where appropriate.

Do not fabricate research findings or claim to have consulted sources that were not actually examined.

## 6.2 Research Before Reimplementation

When recreating, replacing, extending, or integrating an existing system:

- Understand how the original system works.
- Identify its actual behavior.
- Research relevant APIs and dependencies.
- Identify edge cases.
- Determine what must be preserved.
- Document important differences between the original and proposed implementation.

Avoid implementing based on superficial descriptions when technical research is necessary.

## 6.3 Research Records

Significant research should be saved in `docs/research/`.

Link relevant research documents from roadmap entries and technical decisions.

Do not repeatedly perform the same research across sessions when a useful research document already exists.

Revisit previous research when new information makes it outdated.

---

# 7. Establish CLAUDE.md

Create a comprehensive root-level `CLAUDE.md`.

This file is the permanent instruction manual for Claude working in this repository.

It should explain:

- Repository organization.
- Project documentation.
- Developer inbox workflow.
- Roadmap conventions.
- Research expectations.
- Development practices.
- Git conventions.
- Testing requirements.
- Session-start procedures.
- Session-end procedures.
- Task continuation and handoff procedures.

Claude must treat `CLAUDE.md` as the primary repository-level instruction document.

Avoid duplicating the entire documentation system inside `CLAUDE.md`. Explain the rules and point to the appropriate documentation.

## 7.1 Session Start Procedure

At the beginning of every new development session:

1. Read `CLAUDE.md`.
2. Read `docs/README.md`.
3. Review `docs/CURRENT_STATE.md`.
4. Review `docs/development/ACTIVE_TASK.md`.
5. Inspect the Git working tree and recent commit history.
6. Check `DEVELOPER_NOTES.md` for new entries.
7. Review relevant sections of the master roadmap.
8. Read documentation related to the current task.
9. Identify the current development priorities.
10. Determine whether there is unfinished work from a previous session.

Do not reread every document in the repository unnecessarily.

Use the current state, active task, roadmap, and relevant documentation to establish context efficiently.

## 7.2 Session End Procedure

Before ending a development session:

1. Update documentation affected by the work.
2. Update roadmap statuses.
3. Update `CURRENT_STATE.md` when appropriate.
4. Update `ACTIVE_TASK.md`.
5. Update the changelog for meaningful changes.
6. Update the development log.
7. Record newly discovered issues.
8. Process eligible developer notes.
9. Record remaining questions and blockers.
10. Provide a concise but informative session report.

Never leave documentation claiming that work is complete when it is not.

## 7.3 Development Practices

Claude should:

- Work incrementally.
- Inspect existing implementations before modifying them.
- Preserve existing functionality.
- Prefer maintainable, modular solutions.
- Follow established conventions for the selected technology.
- Avoid unnecessary dependencies.
- Avoid unnecessary abstractions.
- Avoid premature optimization.
- Avoid large rewrites without justification.
- Reuse existing systems where appropriate.
- Keep changes focused on the requested task.
- Identify unintended side effects.
- Test changes whenever practical.
- Document significant technical decisions.
- Never claim something works without verification.

Do not introduce a new framework, library, service, or major dependency without evaluating whether it is actually needed.

## 7.4 Scope Control

Do not expand a task unnecessarily.

When implementing a requested feature:

- Identify its actual requirements.
- Determine the minimum complete implementation.
- Identify dependencies.
- Avoid unrelated improvements.
- Avoid adding speculative functionality.
- Document additional opportunities separately.

If an issue outside the current scope is discovered, record it in the appropriate documentation or roadmap rather than silently expanding the task.

## 7.5 Error Handling

When something fails:

1. Identify the actual failure.
2. Investigate the cause.
3. Avoid repeatedly applying the same unsuccessful approach.
4. Determine whether the issue is environmental, architectural, or implementation-related.
5. Document unresolved problems.
6. Report any remaining blockers accurately.

Do not hide failures by creating superficial workarounds that leave the underlying problem unresolved.

---

# 8. Establish Task Continuation and Handoff Procedures

Development may span multiple Claude sessions, context windows, or usage limits.

The repository must retain enough information for work to resume without reconstructing the entire development history.

This is especially important for large tasks.

## 8.1 Active Task Tracking

Use `docs/development/ACTIVE_TASK.md` to maintain the current substantial task.

Keep it updated throughout development rather than waiting until the end.

For lengthy tasks, maintain:

- Original objective.
- Requirements.
- Current implementation state.
- Work completed.
- Files changed.
- Tests performed.
- Outstanding work.
- Known problems.
- Decisions made.
- Exact next steps.

## 8.2 Task Checkpoints

Break substantial work into logical checkpoints.

After completing an important stage:

- Verify the completed work.
- Update the active task.
- Update relevant documentation.
- Update roadmap progress.
- Record any new blockers.
- Create a Git checkpoint when appropriate.

Do not wait until the entire task is finished to preserve progress.

## 8.3 Context and Usage Limits

If a task is approaching a context limit, usage limit, or session interruption:

- Stop at a safe point where possible.
- Save the current implementation state.
- Update `ACTIVE_TASK.md`.
- Record the exact next action.
- Identify incomplete or unverified work.
- List relevant files and documentation.
- Provide a clear handoff summary.

The goal is to allow the next Claude session to resume the task directly.

Do not start unrelated work when an important task is partially completed.

## 8.4 Resuming Work

When continuing an existing task:

- Review the active task.
- Inspect the current Git state.
- Verify the implementation against the recorded progress.
- Check whether any relevant files changed since the previous session.
- Continue from the next unfinished step.

Do not blindly trust a previous session's claim that a task is complete. Verify the current state before proceeding.

---

# 9. Establish Git and Version Control Practices

Git should be used to preserve development history and provide recoverable checkpoints.

Inspect existing Git configuration before making changes.

If Git is not initialized and the repository is appropriate for version control, initialize it.

## 9.1 Git Expectations

- Preserve existing branches and remotes.
- Do not discard existing uncommitted changes.
- Keep generated files, temporary files, build outputs, caches, and secrets out of version control.
- Track source code, configuration, documentation, and project assets where appropriate.
- Maintain a useful `.gitignore`.
- Avoid committing credentials, API keys, passwords, tokens, or other secrets.
- Avoid unnecessarily large or generated files.

Adapt `.gitignore` to the actual technology once project-specific setup is performed.

## 9.2 Commit Checkpoints

Use meaningful commits to preserve important milestones.

Good checkpoint opportunities include:

- Initial repository setup.
- Completion of a significant feature.
- Completion of a development phase.
- Major architectural changes.
- Verified bug fixes.
- Important refactoring milestones.

Commit messages should describe the actual changes.

Do not create meaningless commits for every tiny operation.

Before committing:

1. Review the working tree.
2. Inspect the diff.
3. Ensure unrelated changes are not included.
4. Verify that no secrets or generated files are included.
5. Confirm that the commit accurately represents the changes.

Do not automatically push to a remote repository without explicit authorization.

Do not rewrite shared Git history or force-push without explicit authorization.

---

# 10. Establish Testing and Verification Practices

Testing is required wherever practical.

The specific testing approach will depend on the project technology and will be established during project-specific setup.

For now, establish the general principles.

Claude must:

- Identify how the project can be tested.
- Use existing test infrastructure where available.
- Add automated tests for meaningful functionality where appropriate.
- Run relevant tests after implementation.
- Perform integration testing when necessary.
- Check for regressions.
- Verify important edge cases.
- Record testing results.
- Document known failures.

Distinguish between:

- Implemented.
- Compiled or built successfully.
- Passed automated tests.
- Manually verified.
- Not yet tested.
- Known to be broken.

These are not interchangeable.

Never report successful testing that was not performed.

For significant features, define completion criteria before implementation whenever practical.

A feature is not complete simply because the code has been written.

---

# 11. Establish Security and Configuration Practices

Apply basic security and configuration discipline to the repository.

Claude should:

- Never hardcode secrets or credentials.
- Use environment variables or appropriate secure configuration mechanisms.
- Avoid committing `.env` files containing real credentials.
- Provide example configuration files where useful.
- Validate external input.
- Apply appropriate permission checks.
- Consider failure modes and error handling.
- Avoid exposing sensitive information in logs.
- Review dependencies for relevant security concerns.

Do not introduce security infrastructure unnecessarily, but do not ignore security requirements when the project needs them.

Document significant security decisions and known risks.

---

# 12. Establish Project-Specific Setup as a Separate Phase

This repository is intentionally technology-neutral.

Do not install or configure a specific engine, framework, runtime, database, compiler, or application stack during this initial task unless the existing project clearly requires it.

Future setup tasks may establish:

- Programming language.
- Framework.
- Game engine.
- Build tools.
- Development environment.
- Database.
- APIs.
- External services.
- Asset pipelines.
- Deployment infrastructure.
- CI/CD.
- Platform-specific requirements.

When that happens:

1. Inspect the existing general repository structure.
2. Preserve the documentation and workflow already established.
3. Add technology-specific directories and documentation.
4. Update `CLAUDE.md` with relevant technical instructions.
5. Update the architecture documentation.
6. Update the roadmap.
7. Document installation and setup procedures.
8. Verify the environment.
9. Avoid replacing the general workflow with a completely separate system.

The general documentation, inbox, roadmap, Git practices, and task-continuation procedures should remain intact.

---

# 13. Initial Documentation Population

Once the repository has been inspected and organized, populate the documentation.

Do not leave empty files with no explanation.

Each document should either:

- Contain relevant discovered information.
- Explain its purpose and what belongs there.
- Explicitly identify information awaiting project input.

Use TBD where appropriate.

The initial documentation should establish what is known about the repository without inventing details.

Update the root `README.md` to explain:

- What the repository is for.
- How the project is organized.
- Where documentation is located.
- How to use the developer notes inbox.
- How to find the roadmap.
- How Claude is expected to work in the repository.

The README should be useful to both human contributors and future development sessions.

---

# 14. Final Verification

Before completing this setup task, perform a thorough review.

Verify:

### Repository
- Existing work has been preserved.
- Directory structure is sensible.
- Git is configured appropriately.
- `.gitignore` is appropriate.
- No secrets have been introduced.

### Documentation
- All required documentation files exist.
- Documents contain useful initial content.
- Links and references are correct.
- Documentation responsibilities are clearly explained.
- The roadmap is initialized.
- Current state is accurate.
- Active task tracking is explained.

### Inbox
- `DEVELOPER_NOTES.md` exists.
- `PROCESSED_NOTES.md` exists.
- Processing rules are documented.
- Approval and clarification requirements are clear.
- Notes cannot be silently lost.

### Claude Workflow
- `CLAUDE.md` exists.
- Session-start instructions are clear.
- Session-end instructions are clear.
- Task continuation procedures are documented.
- Research expectations are established.
- Git checkpoint practices are established.
- Testing and verification requirements are established.

### Project Integrity
- No project-specific architecture has been invented.
- No gameplay or application features have been implemented.
- No unnecessary technology dependencies have been installed.
- No existing functionality has been modified unnecessarily.

---

# 15. Final Report

When everything is complete, provide a detailed report containing:

1. Repository inspection findings.
2. Directory structure established.
3. Documentation created.
4. Developer inbox workflow established.
5. Roadmap system established.
6. Claude Code instructions established.
7. Task continuation and checkpoint procedures.
8. Git configuration and status.
9. Testing and verification performed.
10. Any issues encountered.
11. Any remaining setup requirements.
12. Any information needed from the project owner before project-specific development begins.

Also provide the recommended next steps for turning this general repository into the actual project environment.

**Stop after completing the general setup.**

Do not begin implementing software features, creating a game, building an application, or making project-specific architectural decisions.

The purpose of this task is to leave behind a clean, documented, reusable development foundation that Claude and human contributors can continue using throughout the entire life of the project.

~~~~

</details>

## Appendix B: N-002: Server Monitoring & Management Application

<details>
<summary>Show original text</summary>

~~~~markdown
# Server Monitoring & Management Application

**Status:** Approved project concept; architecture research and planning required.

## 1. Project Overview

Create a standalone desktop GUI application for monitoring and managing multiple Linux machines from one central interface.

Initially, the application will monitor:
- Primary desktop PC.
- TV-PC.
- Remote server.

The application should support adding additional machines without architectural changes.

The long-term goal is to create a centralized machine-management application combining resource monitoring, process management, service management, SSH terminal access, and system diagnostics.

## 2. Approved Technology and Design Decisions

| Area | Decision |
|---|---|
| Primary platform | Linux |
| Local machine monitoring | Direct local system monitoring |
| Remote machine monitoring | SSH |
| Terminal | Embedded terminal and external terminal support |
| Historical metrics | Stored locally on the desktop |
| Visual theme | Dark |
| GUI framework | PySide6 is the preferred recommendation; confirm during research |
| Deployment model | Agentless initially |

Windows compatibility is not an initial requirement.

## 3. GUI and Technology

- Research and select an appropriate Python GUI framework.
- PySide6 is currently preferred.
- Create a modern, polished desktop interface.
- Use a modular architecture that allows additional functionality without major rewrites.
- Keep monitoring, connection management, terminal functionality, historical storage, and system management as separate logical components.

## 4. Main Dashboard

Display all configured machines simultaneously in an overview dashboard.

Provide an alternative tabbed layout where each machine has its own dedicated view.

Each machine should display:
- CPU utilization.
- CPU model and processor information.
- Memory usage and available memory.
- Storage devices, capacity, and available space.
- Network upload/download activity.
- System uptime.
- Load average.
- Running process count.
- Operating system and kernel information.
- Connection status.

Provide detailed machine views with historical performance graphs and additional system information.

The local machine should be monitored directly through local system interfaces rather than connecting to itself over SSH.

Remote machines should use SSH.

## 5. Process and Resource Monitoring

- Display running processes.
- Sort processes by CPU and memory utilization.
- Show process IDs, names, owners, and resource consumption.
- Provide the ability to terminate processes through an explicit user action.
- Display mounted storage devices and their utilization.
- Monitor network traffic and system resource trends.

## 6. SSH Connection Management

Provide a settings interface for adding, editing, and removing machines.

Each machine configuration should include:
- Display name.
- IP address or hostname.
- SSH port (default 22).
- SSH username.
- SSH private-key location.

Security requirements:
- Never store SSH passwords in application configuration.
- Prefer SSH key authentication.
- Support the system SSH agent where available.
- Support passphrase-protected SSH keys.
- Verify SSH host fingerprints.
- Do not require a separate monitoring agent for initial deployment.

Include an instructional section explaining how to:
- Generate SSH keys.
- Deploy public keys to remote machines.
- Configure key permissions.
- Verify passwordless SSH access.
- Troubleshoot authentication and connection issues.

## 7. Integrated Console

Provide an interactive SSH terminal for every remote machine.

For the local machine, provide a locally executed terminal.

Requirements:
- Multiple simultaneous terminal sessions.
- Clearly identify the machine associated with each terminal.
- Terminal tabs and optional split-terminal layouts.
- Command history.
- Copy and paste.
- Reconnection support.
- Embedded terminal functionality.
- Option to open an external terminal application.
- Execute commands as the configured SSH user on remote machines.

Do not automatically execute commands with elevated privileges.

## 8. System Management

Investigate adding:
- Inspect system services.
- Start, stop, and restart services.
- Inspect recent system logs.
- Inspect and terminate processes.
- Execute custom commands.
- Save frequently used commands as reusable shortcuts.

Management operations should require explicit user interaction and appropriate confirmation for potentially destructive actions.

## 9. Historical Monitoring and Alerts

Historical metrics will be stored locally on the desktop running the application.

Investigate implementing:
- Historical CPU, memory, disk, and network graphs.
- Configurable polling intervals.
- Configurable resource thresholds.
- Alerts for high resource utilization.
- Notifications when machines disconnect or reconnect.
- Last-known metrics when a machine becomes unavailable.
- Configurable historical data retention.

Historical data should be associated with its respective machine.

The application should not lose previously collected historical information when a machine disconnects.

## 10. Connection Architecture

Prefer agentless monitoring initially.

Use SSH to retrieve remote system metrics through standard Linux utilities rather than requiring software installation on every monitored machine.

Monitor the local machine directly using appropriate local system interfaces.

Design the monitoring subsystem so an optional lightweight agent could be introduced later if necessary.

A disconnected machine must not affect monitoring of other machines.

Implement automatic reconnection with sensible retry intervals.

Monitoring should be read-only by default. Management and command execution should be separate, explicit operations.

## 11. Initial Development Roadmap

Suggested development phases:

**Phase 1 — Foundation**
- Establish project structure and documentation.
- Select and configure GUI framework.
- Implement application settings and configuration storage.
- Establish the machine connection architecture.

**Phase 2 — Monitoring**
- Implement direct local monitoring.
- Implement remote SSH monitoring.
- Create machine overview dashboard.
- Implement individual machine views.
- Add connection status and automatic reconnection.

**Phase 3 — Historical Data**
- Implement local historical metric storage.
- Add historical graphs.
- Implement configurable polling and retention.

**Phase 4 — Terminal**
- Implement embedded terminal functionality.
- Implement external terminal launching.
- Support multiple simultaneous sessions.

**Phase 5 — System Management**
- Implement process inspection and management.
- Implement service inspection and management.
- Add system log inspection.
- Add reusable commands.

**Phase 6 — Alerts and Polish**
- Implement configurable alerts.
- Add desktop notifications.
- Improve dashboard customization.
- Add error handling and connection diagnostics.
- Perform comprehensive testing.

These phases are a proposed roadmap, not authorization to implement every feature immediately. Research and document the architecture before beginning implementation.

## 12. Remaining Design Questions

The following decisions still require investigation or approval:

- Which Linux distributions and versions must be supported?
- How should remote system metrics be retrieved efficiently?
- What database should store historical metrics locally?
- What should the default polling interval and retention period be?
- Should service management use systemd exclusively initially?
- Should terminal sessions use the system SSH executable or a dedicated SSH library?
- Should alerts support only desktop notifications initially, or also other notification providers?
- Should dashboard layouts and machine configurations be backed up/exportable?
- How should application updates and distribution be handled?

## 13. Overall Design Goals

The application should eventually feel like a centralized control panel for all my machines.

It should make it easy to see which machines are healthy, identify resource problems, investigate processes, inspect services, and execute commands without manually opening separate SSH sessions.

Prioritize reliability, security, low resource consumption, and ease of use.

Keep the architecture modular and extensible. Additional monitoring capabilities and management features should be easy to introduce later.
~~~~

</details>

## Appendix C: N-003: Test machines

<details>
<summary>Show original text</summary>

~~~~markdown
- note, you can add localhost for testing, as well as 'ssh server' to connect to my remote server, and 'ssh tvpc' to connect to my tv-pc for nodes to display
~~~~

</details>

