# Research

Research findings that inform technical decisions. One document per topic, named after its roadmap research task, for example `RES-01-gui-framework.md`.

Each research document should include: objective, questions, findings, sources (only those actually consulted), relevant technical details, conclusions, recommendation, and remaining uncertainties. Distinguish verified facts from assumptions.

Do not repeat research that already has a document here; update the existing one if new information makes it outdated.

## Research index

Completed: RES-01 [GUI framework](RES-01-gui-framework.md), RES-02 [remote metrics](RES-02-remote-metrics.md), RES-03 [SSH approach](RES-03-ssh-approach.md), RES-04 [embedded terminal](RES-04-embedded-terminal.md), RES-05 [history storage](RES-05-history-storage.md), RES-06 [service and log management](RES-06-service-log-management.md), RES-07 [packaging](RES-07-packaging.md) (all 2026-11-28). The rest have not been started. Details and completion criteria are in [`../development/MASTER_ROADMAP.md`](../development/MASTER_ROADMAP.md), Phase 1.

| ID | Topic | Related questions |
|---|---|---|
| RES-01 | GUI framework confirmation (PySide6 preferred) | TD-007 |
| RES-02 | Efficient agentless remote metric collection over SSH | Q-02 |
| RES-03 | SSH library vs system `ssh`; auth, agent, passphrases, host keys, `~/.ssh/config` aliases | Q-06 |
| RES-04 | Embedded terminal approach and external terminal launching | Q-06 |
| RES-05 | Local historical metric storage, default polling interval and retention | Q-03, Q-04 |
| RES-06 | Service and log management scope (systemd/journald) | Q-05 |
| RES-07 | Packaging, distribution, and updates | Q-09 |
| RES-08 | Supported Linux distributions and versions | Q-01 |
| RES-09 | Notification providers | Q-07 |
