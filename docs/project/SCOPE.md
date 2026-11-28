# Scope

## Included (approved concept)

- Desktop GUI application in Python for Linux.
- Monitoring the local machine directly and remote Linux machines over SSH (agentless).
- Overview dashboard, tabbed per-machine layout, and detailed machine views.
- Process listing, sorting, and explicit termination.
- Machine configuration (add/edit/remove) with key-based SSH and host fingerprint verification.
- In-app SSH key setup and troubleshooting guide.
- Embedded terminals (SSH for remote, local shell for local) and an external-terminal option.
- Local storage of historical metrics.

## Included but pending research ("investigate")

These are in the concept but the notes ask for investigation first. They are not approved for implementation until research is documented and approved.

- System management: services (inspect/start/stop/restart), recent logs, custom commands, saved command shortcuts.
- Historical graphs, configurable polling and retention, last-known metrics.
- Configurable thresholds, utilization alerts, connect/disconnect notifications, desktop notifications.

## Excluded (for now)

- **Windows support:** not an initial requirement.
- **Monitoring agents:** not required for initial deployment. The design must allow an optional lightweight agent later.
- **Storing SSH passwords:** never, by requirement (FR-SSH-01).
- **Automatic privilege elevation:** commands are never run with elevated privileges automatically (FR-TERM-12).
- **Write/management actions by default:** monitoring is read-only; management is separate and explicit.

## Not yet decided

See the NEEDS MY INPUT section of [`../_notes_from_dev.md`](../_notes_from_dev.md): supported distributions, alert providers beyond desktop notifications, config/layout export, and distribution/update method.

## Current development boundaries

As of 2026-11-28 the repository contains documentation only. No application code exists. Implementation starts after the architecture research in Phase 1 is documented and approved (see [`../development/MASTER_ROADMAP.md`](../development/MASTER_ROADMAP.md)).

## Known limitations (anticipated)

- Agentless SSH collection depends on standard utilities and `/proc` being available on each remote machine, and on the SSH user's permissions.
- Some management operations (services, some logs) may need privileges the SSH user does not have; since elevation is never automatic, these will be limited by design.

## Scope changes

| Date | Change |
|---|---|
| 2026-11-28 | Initial scope recorded from developer notes. |
