"""A small in-process SSH server for tests (FND-04), built on asyncssh's server API.

Accepts public-key auth only, for keys listed in ``authorized``. Supports a few
commands: ``echo <text>``, ``cat`` (echoes stdin), ``sleep <seconds>``, ``exit <n>``.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
from pathlib import Path

import asyncssh


async def _handle(process: asyncssh.SSHServerProcess) -> None:
    cmd = process.command or ""
    if cmd.startswith("echo "):
        process.stdout.write(cmd[5:] + "\n")
        process.exit(0)
    elif cmd == "cat":
        data = await process.stdin.read()
        process.stdout.write(data)
        process.exit(0)
    elif cmd.startswith("sleep "):
        await asyncio.sleep(float(cmd.split()[1]))
        process.exit(0)
    elif cmd.startswith("exit "):
        process.exit(int(cmd.split()[1]))
    else:
        process.stderr.write(f"unknown command: {cmd}\n")
        process.exit(127)


@dataclass
class TestServer:
    port: int
    host_key: asyncssh.SSHKey
    connections: list

    def drop_all(self) -> None:
        """Close every accepted connection from the server side (simulates a lost link)."""
        for conn in self.connections:
            conn.abort()
        self.connections.clear()


@contextlib.asynccontextmanager
async def ssh_server(tmp: Path, authorized: list[asyncssh.SSHKey], host_key=None, port: int = 0):
    host_key = host_key or asyncssh.generate_private_key("ssh-ed25519")
    auth_file = tmp / f"authorized_keys_{id(authorized)}"
    auth_file.write_text("".join(k.export_public_key().decode() for k in authorized))
    connections: list = []
    server = await asyncssh.listen(
        "127.0.0.1",
        port,
        server_host_keys=[host_key],
        authorized_client_keys=str(auth_file),
        process_factory=_handle,
        password_auth=False,
        kbdint_auth=False,
        acceptor=connections.append,
    )
    port = server.sockets[0].getsockname()[1]
    try:
        yield TestServer(port=port, host_key=host_key, connections=connections)
    finally:
        for conn in connections:
            conn.abort()
        server.close()
        await server.wait_closed()


def write_key(path: Path, key: asyncssh.SSHKey, passphrase: str | None = None) -> Path:
    key.write_private_key(str(path), passphrase=passphrase)
    path.chmod(0o600)
    return path


def known_hosts_line(port: int, key: asyncssh.SSHKey) -> str:
    return f"[127.0.0.1]:{port} {key.export_public_key().decode().strip()}\n"
