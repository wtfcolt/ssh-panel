"""Host key verification against known_hosts files (FR-SSH-05, TD-016).

Trusted keys come from the user's OpenSSH files (``~/.ssh/known_hosts`` and
``/etc/ssh/ssh_known_hosts``) plus ssh-panel's own file of keys the user accepted in
the app. New keys are written only to ssh-panel's own file, never to ``~/.ssh``,
until the owner decides otherwise (inbox Q-06).

asyncssh treats ``known_hosts=[]`` or ``None`` as "do not verify" (verified in RES-03,
RISK-07). We always pass a callable instead, which also tells us whether a failed
check means "unknown host" or "changed key".
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence
from pathlib import Path

import asyncssh


def default_openssh_files() -> tuple[Path, ...]:
    """The user's and the system's OpenSSH known_hosts files (resolved when called)."""
    return (Path("~/.ssh/known_hosts").expanduser(), Path("/etc/ssh/ssh_known_hosts"))


# Same preference as OpenSSH, so the fingerprint shown matches what `ssh` would show.
FINGERPRINT_KEY_ALGS = (
    "ssh-ed25519",
    "ecdsa-sha2-nistp256",
    "ecdsa-sha2-nistp384",
    "ecdsa-sha2-nistp521",
    "rsa-sha2-512",
    "rsa-sha2-256",
    "ssh-rsa",
)


def _host_pattern(host: str, port: int) -> str:
    return host if port == 22 else f"[{host}]:{port}"


class HostKeyStore:
    def __init__(self, app_file: Path, openssh_files: Sequence[Path] | None = None):
        self.app_file = Path(app_file)
        self.openssh_files = tuple(
            default_openssh_files() if openssh_files is None else openssh_files
        )

    def _readable_files(self) -> list[str]:
        files = [*self.openssh_files, self.app_file]
        return [str(f) for f in files if f.is_file() and os.access(f, os.R_OK)]

    def make_checker(self) -> _Checker:
        return _Checker(self._readable_files())

    def accept(self, host: str, port: int, key: asyncssh.SSHKey) -> None:
        """Record a key the user explicitly accepted after seeing its fingerprint."""
        line = f"{_host_pattern(host, port)} {key.export_public_key('openssh').decode().strip()}\n"
        self.app_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(self.app_file, "a", encoding="utf-8") as fh:
            fh.write(line)
        os.chmod(self.app_file, 0o600)


class _Checker:
    """Callable passed to asyncssh as ``known_hosts``; remembers what it matched."""

    def __init__(self, files: list[str]) -> None:
        self._known = asyncssh.read_known_hosts(files) if files else None
        self.had_trusted_keys = False
        self.host: str | None = None
        self.port: int | None = None

    def __call__(self, host: str, addr: str, port: int | None):
        self.host = host
        self.port = port or 22
        if self._known is None:
            return ((), (), ())
        result = self._known.match(host, addr, port)
        if result[0] or result[1]:  # trusted host keys or CA keys
            self.had_trusted_keys = True
        return result


async def fetch_host_key(target: str, port: int | None, timeout: float) -> asyncssh.SSHKey | None:
    """Fetch the server's host key without authenticating, to show its fingerprint.

    ``target`` may be an ``~/.ssh/config`` alias; asyncssh resolves it the same way
    as for the real connection.
    """
    try:
        return await asyncio.wait_for(
            asyncssh.get_server_host_key(
                target,
                port if port is not None else (),
                server_host_key_algs=list(FINGERPRINT_KEY_ALGS),
            ),
            timeout,
        )
    except (OSError, asyncssh.Error, TimeoutError):
        return None
