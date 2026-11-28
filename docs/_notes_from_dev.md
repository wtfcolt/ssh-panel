# Notes Inbox

## Purpose

This document is an ongoing inbox for new ideas, feature requests, corrections, design decisions, questions, and other development notes for this project.

When Claude usage limits prevent me from continuing development, I'll use this file to record things I want to work on, ideas I have, changes I want considered, or questions that need addressing.

These notes should be reviewed whenever development resumes.

## Instructions for Claude

1. **Read this document at the beginning of each development session.** Check it for new notes before continuing other roadmap work.

2. **Review each note carefully.** Understand what I'm requesting, identify the affected systems, and inspect the existing implementation and documentation before making assumptions.

3. **Update the appropriate documentation.** Incorporate each note into the relevant project documents, such as:
   - `MASTER_ROADMAP.md`
   - `CURRENT_STATUS.md`
   - Feature-specific design and research documents
   - Architecture and technical documentation
   - Implementation plans and task lists where appropriate

4. **Preserve the intent of my notes.** Do not silently reinterpret, discard, or substantially change an idea. Do not unnecessarily rewrite my original wording.

5. **Identify dependencies and conflicts.** Check whether a new idea conflicts with existing decisions, implemented features, technical limitations, project architecture, or other roadmap items. Document these conflicts rather than silently choosing a direction.

6. **Distinguish ideas from approved decisions.** Adding something to the roadmap does not automatically authorize implementation. Clearly identify whether an item is:
   - An idea for consideration
   - A research task
   - An approved design decision
   - An approved implementation task

7. **Do not implement new features solely because they appear in this document.** Unless I explicitly authorize implementation, incorporate them into the appropriate documentation and roadmap for future discussion or approval.

8. **Keep this file as an inbox.** Once a note has been fully reviewed and incorporated into the appropriate documents, move it into `_notes_processed.md`. Do not delete the original note without preserving its intent and relevant details.

9. **Keep the input area clean.**
   - Do not clutter this file with implementation reports, lengthy explanations, or completed work.
   - Leave notes requiring clarification, a design decision, or my approval in this file.
   - Clearly mark unresolved notes with **NEEDS MY INPUT**.
   - Explain exactly what needs clarification and why the decision matters.
   - Include relevant research findings and recommendations when available.

10. **Maintain `_notes_processed.md` as a historical record.** For each processed note, record:
    - Original idea or request.
    - Date processed.
    - Documentation updated.
    - Disposition: researched, added to roadmap, approved, rejected, implemented, or otherwise resolved.
    - Important findings or decisions.

    Keep entries concise. This is a historical record, not another roadmap.

11. **Revisit unresolved notes.** At the beginning of each development session, check whether previously unresolved items have received answers. Once resolved, update the documentation and move the note to `_notes_processed.md`.

12. **Report what was processed.** At the end of reviewing this file, summarize:
    - Notes incorporated into documentation.
    - Notes moved to `_notes_processed.md`.
    - Questions requiring my input.
    - Items awaiting approval.
    - Conflicts or dependencies discovered.

## Important Workflow Rules

- Do not unnecessarily interrupt ongoing development to ask questions that can reasonably be investigated independently.
- When something is blocked by a missing decision, continue with unrelated roadmap work where possible.
- Do not make irreversible architectural or design decisions on my behalf.
- Research technical questions before recommending an implementation.
- Prefer updating existing documentation over creating redundant documents.
- Keep project status and roadmap documentation consistent with the actual implementation.
- Do not mark work as completed until it has been verified.
- Preserve important historical decisions so future development sessions do not repeat previously resolved discussions.

## Notes

<!-- Add new ideas, requests, corrections, and questions below this line. -->

_Inbox processed 2026-11-28. Notes N-001 (repository setup template), N-002 (Server Monitoring & Management Application), and N-003 (test machines) were moved to [`_notes_processed.md`](_notes_processed.md). Open decisions from them are below._

## NEEDS MY INPUT

Answer inline under any item (a word or two is fine). Items come from N-002 section 12 unless noted. Claude's suggestions are starting points from general knowledge, not finished research; the linked research task will verify them.

### Q-01: Which Linux distributions and versions must be supported? **NEEDS MY INPUT**
- **Why it matters:** Decides which utilities and output formats the SSH collector can rely on, and the minimum Python/Qt versions. Blocks RES-08 and affects RES-02.
- **What's needed:** The distro and version of your desktop, the TV-PC, and the server, and whether anything beyond those three must work.
- **Suggestion:** Support exactly those three first; read metrics from `/proc` where possible, since it is the same on every modern distro.
- **Research update (RES-01, RES-02, 2026-11-28):** Monitored machines only need `/proc`, `sh`, and `df`, so almost any modern Linux works. The desktop needs glibc 2.34+ (for example Ubuntu 22.04+, Debian 12+, Fedora 35+) and Python 3.11+ for the current PySide6 and terminal wheels. Working assumption until you answer: your desktop meets that.

### Q-02: How should remote metrics be retrieved efficiently? (researched, approve with FND-01)
- [RES-02](research/RES-02-remote-metrics.md): one batched `sh -s` script per poll over a persistent connection, reading `/proc` and `df`. Measured about 12 ms of remote CPU and 4 KB per poll; at a 2 s interval about 0.6 % of one core. Part of the FND-01 proposal (TD-014).

### Q-03: What database should store historical metrics locally? **NEEDS MY INPUT** (after RES-05)
- **Why it matters:** Hard to change once history exists.
- **Suggestion:** SQLite (in the Python standard library, single file, no server). Will confirm in RES-05 unless you already have a preference.

### Q-04: Default polling interval and retention period? **NEEDS MY INPUT**
- **Why it matters:** Sets remote load (NFR-03), disk use, and graph detail.
- **Suggestion (to verify in RES-05):** poll every 2 to 5 seconds while the app is open; keep full detail for about a day and downsampled history for about 30 days. Do you want history collected only while the app runs, or also in the background?

### Q-05: Should service management use systemd exclusively at first? **NEEDS MY INPUT**
- **Why it matters:** Supporting other init systems multiplies work. Also, start/stop/restart usually needs root, and the app never elevates automatically, so how should privileged actions work (for example, an explicit `sudo` prompt you approve each time, or only what your SSH user may do)?
- **Suggestion:** systemd only at first, if all three machines use it (see Q-01).

### Q-06: System `ssh` executable or a dedicated SSH library for terminals (and monitoring)? **NEEDS MY INPUT** (after RES-03)
- **Why it matters:** Using system `ssh` reuses your `~/.ssh/config` (including the `server` and `tvpc` aliases), agent, and known_hosts for free. A Python library gives more control inside the app but needs its own config and host-key handling. Also decides whether machines can be added by alias instead of hostname/user/key.
- **Suggestion:** Wait for RES-03; leaning toward system `ssh` for terminals. Do you want ssh-panel to read your existing `~/.ssh/config`?
- **Research update ([RES-03](research/RES-03-ssh-approach.md), 2026-11-28):** Recommend both: the asyncssh library for monitoring (persistent connection, 14 ms per poll) and system `ssh` inside the embedded terminal. Both read your `~/.ssh/config`, so machines can be added as `server` and `tvpc`. Also needed: may ssh-panel append newly accepted host keys to your `~/.ssh/known_hosts` (recommended, so the terminal and monitoring agree), or should it keep its own file?

### Q-07: Alerts: desktop notifications only at first, or other providers too? **NEEDS MY INPUT**
- **Suggestion:** Desktop notifications only for the first release; list any others you want later (email, phone push, chat).

### Q-08: Should machine configurations and dashboard layouts be exportable / backed up? **NEEDS MY INPUT**
- **Why it matters:** Affects config file format choice early (FND-03). Exports must never include secrets.
- **Suggestion:** Yes, as a plain-text config file you can copy; add explicit export later (ALRT-06).

### Q-09: How should updates and distribution be handled? **NEEDS MY INPUT** (low priority)
- **Suggestion:** Run from source for personal use until M-6, then decide on packaging (RES-07).

### Q-10: Confirm documentation file names (from N-001 vs this inbox's header). **NEEDS MY INPUT**
- **Conflict:** The setup template (N-001) asked for root-level `DEVELOPER_NOTES.md` / `PROCESSED_NOTES.md` and `docs/CURRENT_STATE.md`. This inbox's header uses `docs/_notes_from_dev.md`, `docs/_notes_processed.md`, and `CURRENT_STATUS.md`.
- **What was done:** Kept this inbox's names, since the file already existed and the template says to adapt to existing structure (TD-011, proposed). Say if you want the template's names instead; renaming is quick.

### Q-11: Project license (new, from RES-04) **NEEDS MY INPUT**
- **Why it matters:** The only mature embedded terminal for PySide6 (QTermWidget) is GPL. Using it makes ssh-panel a GPL program if you ever distribute it. For personal use it changes nothing.
- **Options:** GPL-3.0 for ssh-panel (recommended, keeps QTermWidget), or a permissive license with the weaker pure-Python terminal termqt (LGPL).
- **Suggestion:** GPL-3.0.

### Q-12: Approve the Phase 1 architecture (FND-01)? **NEEDS MY INPUT**
- **What's needed:** Approval (or changes) of the proposal in [`architecture/OVERVIEW.md`](architecture/OVERVIEW.md) and [ADR 0001](architecture/decisions/0001-core-stack-and-architecture.md): PySide6, asyncssh for monitoring, system `ssh` in a QTermWidget terminal, batched `/proc` collection, one background asyncio thread, JSON config, host keys from known_hosts.
- **Why it matters:** FND-02..05 (project setup, config, tests, connections) are Awaiting Approval until this is approved.

---

<!-- New notes go below this line. -->
