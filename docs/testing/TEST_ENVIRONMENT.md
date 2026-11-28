# Test Environment

## Test machines

From the developer notes (processed 2026-11-28):

> "you can add localhost for testing, as well as 'ssh server' to connect to my remote server, and 'ssh tvpc' to connect to my tv-pc for nodes to display"

| Machine | Access | Use |
|---|---|---|
| localhost (developer's desktop) | Local, direct system interfaces | Local collector, local terminal |
| Remote server | `ssh server` | Remote SSH collector and terminal |
| TV-PC | `ssh tvpc` | Remote SSH collector and terminal |

Observed 2026-11-28 (read-only): desktop Linux Mint 22.3 (Ubuntu noble base, Python 3.12.3); `server` Ubuntu 26.04.1 LTS (kernel 7.0.0-38-generic); `tvpc` Linux Mint 22.3 (kernel 7.0.0-42-generic). All use systemd; key-based SSH to both remotes works non-interactively.

### Notes and constraints

- **Do not take screenshots on the developer desktop with `gnome-screenshot`.** On 2026-11-28 `gnome-screenshot -w` crashed Cinnamon (core dump in `grab_window_screenshot`, libcinnamon.so) and dropped the session into fallback mode. Prefer asking the owner, or a read-only X tool such as `xwd`, and only when needed.
- A launch without `libxcb-cursor0` makes Qt abort (core dump) because no platform plugin loads; this is expected Qt behaviour, fixed by installing the package.

- `server` and `tvpc` are SSH aliases, presumably defined in the developer's `~/.ssh/config` on their desktop. Their real hostnames, users, ports, and keys are **not recorded** in the repository and should not be. ssh-panel's own machine configuration (FR-MACH-04) asks for hostname, port, user, and key path, so whether ssh-panel should read `~/.ssh/config` aliases directly is an open design point (part of RES-03).
- These aliases work only on the developer's machine. Cloud or CI sessions cannot reach them; remote-machine testing there needs another target (for example a local `sshd` on 127.0.0.1 or a container), to be decided in Phase 1.
- Monitoring is read-only by default. Management features (kill process, restart service) must not be exercised against `server` or `tvpc` without the owner's explicit go-ahead, since these are real machines.
- localhost can be used both as the local machine and, if useful for testing, as an SSH target via 127.0.0.1, but in the product the local machine is never monitored over SSH (FR-MON-01).

## Cloud-session SSH target (verified 2026-11-28)

In a cloud container (Ubuntu 24.04) a real SSH target can be created for testing: `apt-get install openssh-server`, generate a key, add it to `~/.ssh/authorized_keys`, run `/usr/sbin/sshd -p 2222 -o ListenAddress=127.0.0.1`, add the host key with `ssh-keyscan`, and define a `Host testbox` alias in `~/.ssh/config`. RES-03 used this for all SSH experiments. PySide6 additionally needs `libegl1 libgl1 libopengl0 libxkbcommon0 libfontconfig1 libdbus-1-3` and `QT_QPA_PLATFORM=offscreen`. Proposed for FND-04: pytest, with SSH tests against this sshd or asyncssh's in-process server.

## Running the tests (FND-04)

```sh
.venv/bin/pytest                 # full suite; no display, no SSH server, no network needed
.venv/bin/pytest -m sshd         # optional: real OpenSSH server via an ~/.ssh/config alias
SSH_PANEL_TEST_HOST=server .venv/bin/pytest -m sshd
```

- `tests/conftest.py` points `HOME` at a temporary directory and removes `SSH_AUTH_SOCK`, so tests never touch the developer's real `~/.ssh`, agent, or config. It sets `QT_QPA_PLATFORM=offscreen`.
- `tests/sshserver.py` is an in-process SSH server (asyncssh server API): public-key auth only, a few test commands, and `drop_all()` to simulate a lost connection.
- The agent test starts its own `ssh-agent` (skipped if not installed).
- The `sshd` test is read-only on the target (`cat /proc/loadavg`) and writes accepted host keys only to a temporary file. It uses the developer's real config, agent, and known_hosts, so the host must already be known.

## Testing strategy

Expected areas:

- Unit tests for metric parsing (SSH command output and local interfaces).
- Integration tests for SSH collection against a controllable SSH target.
- Failure tests: disconnects, timeouts, host-key mismatch, auth failure, one machine down while others continue (FR-MON-04).
- Manual GUI verification against the three real test machines.

Record results using the distinctions required by the developer notes: implemented, built, passed automated tests, manually verified, not yet tested, known broken.

## Management actions on the real machines

Owner decision 2026-11-28: tests against `server` and `tvpc` stay read-only (list services, read logs, connection check). Ending processes, and starting/stopping/restarting services, are tested only on localhost and the in-process test server.
