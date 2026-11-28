# RES-06: Service and log management (systemd, journald, privileges)

**Status:** Completed 2026-11-28. **Feeds:** Q-05 (answered: systemd only, sudo typed by the owner in a terminal), TD-020, MGMT-02/03.

## Question

How should ssh-panel list and control services and read logs on the three machines, agentlessly, without ever elevating privileges automatically?

## Method

Read-only commands run as the normal user on the developer desktop (localhost) and over SSH on `server` and `tvpc` (2026-11-28): `systemctl --version`, `id -nG`, `systemctl list-units --type=service --all --plain --no-legend --no-pager`, `systemctl list-unit-files --type=service --no-legend --no-pager`, the same `list-units` with `--output=json`, `journalctl -n 3 -o json -q`, `journalctl -n 1 -p err`, `systemctl show ssh.service -p …`, and `journalctl -n 1` to look for the "not seeing messages from other users" hint. Option names were checked against `systemctl --help` and `journalctl --help` of systemd 255. Nothing was started, stopped or changed; no sudo was used.

## Findings

| | localhost (desktop) | server | tvpc |
|---|---|---|---|
| systemd | 255 (255.4-1ubuntu8.19) | 259 (259.9-0ubuntu0.1) | 255 (255.4-1ubuntu8.19) |
| User groups | adm, sudo, … | adm, sudo, docker, lxd, … | adm, sudo, … |
| Full system journal readable | yes (adm) | yes (adm) | yes (adm) |

- **Service list:** `list-units --plain --no-legend` gives `unit load active sub description` separated by padding on all three. Some rows have `load = not-found` (units referenced by others but not installed, e.g. `auditd.service`); these are now hidden. Failed units appear with `active = failed`. `list-unit-files` gives `unit state preset`; states seen: enabled, disabled, static, masked; template units end in `@.service`.
- **JSON for units:** `list-units --output=json` also works on systemd 255 and 259 (one array of `{unit, load, active, sub, description}`). The plain format is kept because it is already parsed, tested, and works on older systemd too; JSON is a fallback if a distro changes columns.
- **Journal:** `journalctl -o json` prints one JSON object per line; `PRIORITY` and `__REALTIME_TIMESTAMP` (µs) are strings. Full entries are about 1 to 1.5 KB, so ssh-panel requests only `--output-fields=PRIORITY,SYSLOG_IDENTIFIER,_SYSTEMD_UNIT,_PID,MESSAGE` and caps lines (default 300, max 5000). Short format can span many lines for one entry (a core dump stack trace on the desktop), another reason to parse JSON.
- **Visibility:** all three users are in `adm`, so no "not seeing messages from other users" hint appeared. ssh-panel still detects that hint and explains how to fix it (add the user to `adm` or `systemd-journal`).
- **`systemctl show`:** properties come back in varying order, so parse by key. It exits 0 even for a unit that does not exist (`LoadState=not-found`); do not rely on its exit code. On `server`, `ssh.service` is `disabled` but running (socket-activated on Ubuntu 26.04).
- **Privileges:** start/stop/restart of system services need root (polkit). Over a non-interactive SSH channel polkit cannot ask, so ssh-panel passes `--no-ask-password` and treats "Interactive authentication required" / "Access denied" as "needs root", then offers `sudo systemctl … -- unit` in an embedded terminal where the owner types the password (TD-020). In the cloud container (systemd installed, not PID 1) `list-units` fails with "System has not been booted with systemd"; ssh-panel now reports that instead of listing services as not loaded.

## Decision

systemd only (owner, Q-05). Plain `list-units` + `list-unit-files`, journal as JSON with selected fields, every action as the SSH user, root actions only through sudo in a terminal the owner types into. Recorded as TD-020.

## Not verified

Start/stop/restart and ending processes on `server`/`tvpc`: the owner chose to keep those machines read-only in tests (2026-11-28). These paths are tested on localhost and the in-process SSH test server.
