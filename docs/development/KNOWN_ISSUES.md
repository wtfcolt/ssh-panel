# Known Issues

Track known problems with: ID, description, severity, affected components, reproduction, status, possible resolution. Archive resolved issues at the bottom instead of leaving stale entries.

## Open

| ID | Description | Severity | Status |
|---|---|---|---|
| ISS-01 | Window does not open on X11 without the system package `libxcb-cursor0` (Qt 6.5+ xcb plugin requirement). Seen on Linux Mint 22.3. | Low (setup) | Documented in README; to be checked by packaging (PKG-01) |

## Risks to watch (not issues yet)

| ID | Risk | Affects | Mitigation |
|---|---|---|---|
| RISK-01 | Agentless SSH polling of several machines could be slow or costly on remote machines if each metric is a separate command | MON-02, NFR-03 | RES-02 done: one batched read per poll on a persistent connection, about 12 ms remote CPU per poll measured; re-measure on real machines |
| RISK-02 | A hung SSH connection could freeze the UI or delay other machines | FR-MON-04 | FND-01: collection off the GUI thread, per-machine timeouts |
| RISK-03 | Embedded terminal widgets may be limited in the chosen GUI framework | TERM-01, TD-007 | RES-04 checked together with RES-01 |
| RISK-05 | pyside6-qtermwidget is built for one exact PySide6 version (installing it downgraded 6.12.0 to 6.11.2) and has one maintainer | TERM-01, FND-02 | Pin PySide6 to the binding's version; keep terminal behind `TerminalSession`; fallback termqt (RES-04) |
| RISK-06 | Using QTermWidget (GPLv2+/GPL-3.0) makes ssh-panel a GPL combined work if distributed | Licensing, PKG-01 | Owner chooses a GPL-compatible project license (Q-11) or the LGPL fallback termqt |
| RISK-07 | asyncssh disables host key checking if passed `known_hosts=[]` or `None` (verified) | FND-05 | Mitigated: `SSHConnection` always passes a checker callable; tests cover unknown and changed keys (TD-016) |
| RISK-04 | Service and log management may need privileges the SSH user lacks, and elevation is never automatic | MGMT-02/03 | RES-06 |

## Resolved

None.
