# Documentation

The persistent source of truth for ssh-panel across sessions. Start with [`CURRENT_STATUS.md`](CURRENT_STATUS.md).

## Structure

```text
docs/
├── README.md                  This index
├── CURRENT_STATUS.md          Quick briefing: status, priorities, next actions
├── _notes_from_dev.md         Developer notes inbox (check every session)
├── _notes_processed.md        History of processed inbox notes
├── project/
│   ├── OVERVIEW.md            What ssh-panel is and why
│   ├── REQUIREMENTS.md        Requirements with stable IDs (FR-, NFR-, TR-, UX-)
│   ├── SCOPE.md               In scope, out of scope, pending research
│   └── GLOSSARY.md            Terminology
├── architecture/
│   ├── OVERVIEW.md            Implemented vs planned architecture
│   ├── TECHNICAL_DECISIONS.md Decision log (TD-NNN)
│   └── decisions/             ADRs (0001 core stack and architecture)
├── development/
│   ├── MASTER_ROADMAP.md      Phases, tasks, statuses, dependencies
│   ├── MILESTONES.md          Milestones and completion criteria
│   ├── ACTIVE_TASK.md         Current substantial task / handoff state
│   ├── DEVELOPMENT_LOG.md     Chronological technical history
│   ├── CHANGELOG.md           User-facing changes
│   └── KNOWN_ISSUES.md        Bugs and risks
├── research/
│   ├── README.md              Research conventions and index
│   └── RES-NN-*.md            One document per research task (RES-01..04 so far)
└── testing/
    └── TEST_ENVIRONMENT.md    Test machines and testing strategy
```

`systems/` (per-component design docs) and `resources/` (external references) will be added when there is content for them, rather than left empty.

## Which document to update

| Change | Update |
|---|---|
| New idea or request from the developer | Arrives in `_notes_from_dev.md`; processed into the docs below, then archived to `_notes_processed.md` |
| New or changed requirement | `project/REQUIREMENTS.md` (and `SCOPE.md` if scope changes) |
| Technical decision | `architecture/TECHNICAL_DECISIONS.md` (+ ADR if substantial) |
| Planned work or status change | `development/MASTER_ROADMAP.md`, then `CURRENT_STATUS.md` |
| Starting/pausing a big task | `development/ACTIVE_TASK.md` |
| End of a session | `DEVELOPMENT_LOG.md`, `CURRENT_STATUS.md`, `CHANGELOG.md` if user-visible |
| Research findings | `research/RES-NN-topic.md` |
| Bug found | `development/KNOWN_ISSUES.md` |

## Rules

- Documentation reflects the actual project. Never describe roadmap items as existing.
- Distinguish implemented, planned, proposed, and experimental.
- Don't silently remove requirements or approved decisions.
- Prefer updating an existing document over creating a new one.
