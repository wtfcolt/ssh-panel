# Known Issues

Track known problems with: ID, description, severity, affected components, reproduction, status, possible resolution. Archive resolved issues at the bottom instead of leaving stale entries.

## Open

None. No application code exists yet.

## Risks to watch (not issues yet)

| ID | Risk | Affects | Mitigation |
|---|---|---|---|
| RISK-01 | Agentless SSH polling of several machines could be slow or costly on remote machines if each metric is a separate command | MON-02, NFR-03 | RES-02: batch reads per poll, reuse connections |
| RISK-02 | A hung SSH connection could freeze the UI or delay other machines | FR-MON-04 | FND-01: collection off the GUI thread, per-machine timeouts |
| RISK-03 | Embedded terminal widgets may be limited in the chosen GUI framework | TERM-01, TD-007 | RES-04 checked together with RES-01 |
| RISK-04 | Service and log management may need privileges the SSH user lacks, and elevation is never automatic | MGMT-02/03 | RES-06 |

## Resolved

None.
