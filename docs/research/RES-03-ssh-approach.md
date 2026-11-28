# RES-03: SSH approach

**Status:** Completed 2026-11-28 (research; recommendation awaits owner approval with FND-01)
**Roadmap:** RES-03 · **Answers (as a proposal):** Q-06 · **Decisions:** TD-012, TD-013, TD-016

## Objective

Choose between a Python SSH library and the system `ssh` executable, for monitoring and for terminals. Must support: key auth, the SSH agent, passphrase-protected keys, host fingerprint verification against known_hosts, and the owner's `~/.ssh/config` aliases (`server`, `tvpc`).

## Method

Read the asyncssh 2.24.2 source and docstrings, then tested in a cloud container against a real OpenSSH `sshd` on 127.0.0.1:2222, reached through a `~/.ssh/config` alias (`Host testbox`). The owner's real machines are not reachable from the cloud, so nothing here was run against `server` or `tvpc`.

## Options

| Option | Notes |
|---|---|
| **asyncssh** 2.24.2 | Pure Python, asyncio, `EPL-2.0 OR GPL-2.0-or-later`. Reads `~/.ssh/config` and `~/.ssh/known_hosts` by default. |
| **paramiko** 5.1.0 | Blocking, thread per connection, `LGPL-2.1`. Has an `SSHConfig` parser, but applying it is left to the caller. Not tested further. |
| **System `ssh`** (OpenSSH) | Everything the owner's terminal already does, for free. For monitoring each poll is a subprocess; needs ControlMaster to be cheap. |

## Verified results

| Check | Result |
|---|---|
| `~/.ssh/config` alias | `asyncssh.connect('testbox')` picked up HostName, Port, User, IdentityFile from `~/.ssh/config`. Supported options include Host, Match, Include, HostName, Port, User, IdentityFile, IdentitiesOnly, IdentityAgent, ProxyJump, ProxyCommand, UserKnownHostsFile, ConnectTimeout, ServerAliveInterval (from `asyncssh/config.py`). |
| Known host | Connected when the host key was in `~/.ssh/known_hosts`. |
| Unknown host | Refused with `HostKeyNotVerifiable` when the trusted list was an empty file. |
| **Pitfall** | `known_hosts=[]` (empty list) **disabled** verification and connected. `known_hosts=None` is documented to disable it too. The app must never pass either. |
| Show a fingerprint for a new host | `asyncssh.get_server_host_key()` returns the key; `get_fingerprint()` gives the `SHA256:...` string. It negotiated **RSA** by default while `ssh` users usually see ED25519, so request the same algorithm order as OpenSSH when showing it. |
| SSH agent | With the only key loaded in `ssh-agent` (no key files), connect succeeded with default options. |
| Passphrase key | Without passphrase: `KeyImportError`. With `passphrase=`: connected. |
| Hung host | A TCP server that never sends an SSH banner: `TimeoutError` after `connect_timeout=2` (2.0 s). |
| Hung command | `conn.run('sleep 30', timeout=2)`: `TimeoutError` after 2.1 s. |
| Poll cost | Persistent asyncssh connection: connect 39 ms once, then **14 ms** median per batched poll. `ssh` with ControlMaster: **18 ms**. New `ssh` per poll: **238 ms**. (30 runs each, localhost, so network latency is near zero.) |
| Test server | asyncssh also has a server API (`listen`, `create_server`), usable for integration tests without a real sshd (not exercised yet; FND-04). |

## Analysis

- **Monitoring:** asyncssh keeps one connection per machine in a single asyncio loop, with per-connection and per-command timeouts and no subprocess per poll. It reuses the user's ssh config, agent, and known_hosts, so `server` and `tvpc` work as aliases. System ssh with ControlMaster is similar in speed but adds a subprocess per poll and control-socket management, and failures arrive as exit codes and stderr text instead of typed exceptions.
- **Terminals:** an interactive terminal is exactly what `ssh` is built for. Running `ssh <alias>` inside the embedded terminal (RES-04) gives the owner's real behaviour: their config, agent, passphrase prompt, known_hosts warnings, and keepalives. A library-driven terminal would need us to reimplement prompts and PTY handling.
- Both paths read the same `~/.ssh/config` and `~/.ssh/known_hosts`, so trust decisions stay consistent.

## Recommendation

1. **Monitoring and management commands: asyncssh**, one persistent connection per remote machine (TD-012).
2. **Terminals: system `ssh`** run inside the embedded terminal; external terminal launches also run `ssh <alias>` (TD-013).
3. **Machines can be defined by `~/.ssh/config` alias** (for example `server`) or by explicit hostname/port/user/key (FR-MACH-04). Explicit fields override the alias.
4. **Host keys (TD-016):** verify against `~/.ssh/known_hosts` (and the config's `UserKnownHostsFile`). Unknown host: refuse, fetch the key, show its SHA256 fingerprint, and add it to known_hosts only if the user accepts. Changed key: refuse with a clear warning and no in-app override; the user fixes it with `ssh-keygen -R`. Never pass an empty or `None` known_hosts.
5. **Passphrases:** prefer the agent. If a key needs a passphrase, prompt the user, keep it in memory for that connection only, never write it anywhere (FR-SSH-01/04).

## Remaining uncertainties

- Behaviour against the owner's real `~/.ssh/config` (it may use options asyncssh lacks, such as `ControlMaster` or `StrictHostKeyChecking`, which asyncssh ignores or does not list). Verify on the developer desktop in FND-05.
- Writing to the user's `~/.ssh/known_hosts` from the app versus an app-owned file: proposed to use the user's file for consistency with the terminal. Owner may prefer otherwise.

## Sources consulted

- asyncssh 2.24.2 source: `asyncssh/connection.py` (`connect`, `get_server_host_key`, option docstrings) and `asyncssh/config.py` (supported client options); `asyncssh/known_hosts.py`.
- PyPI metadata for asyncssh 2.24.2 and paramiko 5.1.0 (installed with pip).
- Experiments above, run 2026-11-28 with OpenSSH from Ubuntu 24.04 packages.
