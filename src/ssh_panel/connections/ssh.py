"""One SSH connection per remote machine, built on asyncssh (TD-012).

Used by the SSH collector, management commands, and file transfers.
Everything here runs on the worker thread's asyncio loop, never on the GUI thread
(TD-015). Secrets: a key passphrase, if needed, is held only in memory on this
object for the life of the connection and is never written anywhere (FR-SSH-01/04).
"""

from __future__ import annotations

import asyncio
import codecs
import contextlib
import enum
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import asyncssh

from ssh_panel.config.models import Machine, MachineKind
from ssh_panel.connections.backoff import Backoff
from ssh_panel.connections.errors import (
    AuthenticationFailed,
    ConnectionFailed,
    HostKeyChanged,
    HostKeyUnknown,
    PassphraseRequired,
    SSHPanelConnectionError,
)
from ssh_panel.connections.hostkeys import HostKeyStore, fetch_host_key

log = logging.getLogger(__name__)

CONNECT_TIMEOUT = 10.0  # seconds
COMMAND_TIMEOUT = 15.0
KEEPALIVE_INTERVAL = 15  # seconds; with COUNT_MAX, a dead link is noticed in about 45 s
KEEPALIVE_COUNT_MAX = 3


class ConnectionState(enum.Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    FAILED = "failed"


class _Client(asyncssh.SSHClient):
    def __init__(self, owner: SSHConnection) -> None:
        self._owner = owner

    def connection_lost(self, exc: Exception | None) -> None:
        self._owner._on_connection_lost(exc)


@dataclass(frozen=True)
class CommandResult:
    exit_status: int | None
    stdout: str
    stderr: str


class SSHConnection:
    def __init__(
        self,
        machine: Machine,
        host_keys: HostKeyStore,
        *,
        connect_timeout: float = CONNECT_TIMEOUT,
        ssh_config: list[str] | None = None,
    ) -> None:
        if machine.kind is not MachineKind.SSH:
            raise ValueError("SSHConnection is only for remote (ssh) machines")
        self.machine = machine
        self.host_keys = host_keys
        self.connect_timeout = connect_timeout
        # None: asyncssh loads ~/.ssh/config if present (lets `server`/`tvpc` aliases work).
        self._ssh_config = ssh_config
        self._passphrase: str | None = None
        self._conn: asyncssh.SSHClientConnection | None = None
        self.state = ConnectionState.DISCONNECTED
        self.last_error: SSHPanelConnectionError | None = None
        self._closed = asyncio.Event()
        self._closing = False

    # ---- secrets held in memory only ---------------------------------------------------

    def set_passphrase(self, passphrase: str | None) -> None:
        """Passphrase for an encrypted key, typed by the user. Kept in memory only."""
        self._passphrase = passphrase or None

    # ---- lifecycle --------------------------------------------------------------------

    @property
    def connected(self) -> bool:
        return self._conn is not None and self.state is ConnectionState.CONNECTED

    async def connect(self) -> None:
        """Connect and authenticate, or raise an SSHPanelConnectionError subclass."""
        await self.close()
        self._closed = asyncio.Event()
        self.state = ConnectionState.CONNECTING
        checker = self.host_keys.make_checker()
        kwargs: dict = {
            "known_hosts": checker,
            "connect_timeout": self.connect_timeout,
            "keepalive_interval": KEEPALIVE_INTERVAL,
            "keepalive_count_max": KEEPALIVE_COUNT_MAX,
            # Key auth only: never fall back to passwords or keyboard-interactive prompts.
            "password": None,
            "kbdint_auth": False,
            "gss_auth": False,
            "client_factory": lambda: _Client(self),
        }
        if self._ssh_config is not None:
            kwargs["config"] = self._ssh_config
        m = self.machine
        if m.port is not None:
            kwargs["port"] = m.port
        if m.user:
            kwargs["username"] = m.user
        if m.key_path:
            kwargs["client_keys"] = [str(Path(m.key_path).expanduser())]
        if self._passphrase is not None:
            kwargs["passphrase"] = self._passphrase
        try:
            self._closing = False
            self._conn = await asyncssh.connect(m.host, **kwargs)
        except asyncssh.HostKeyNotVerifiable as exc:
            error = await self._host_key_error(checker, exc)
            self._fail(error)
            raise error from exc
        except asyncssh.KeyEncryptionError as exc:
            error = PassphraseRequired(
                "The passphrase for the SSH key is incorrect.", key_path=m.key_path
            )
            self._fail(error)
            raise error from exc
        except asyncssh.KeyImportError as exc:
            msg = str(exc)
            if "passphrase" in msg.lower() or "decrypt" in msg.lower():
                error: SSHPanelConnectionError = PassphraseRequired(
                    "The SSH key is protected by a passphrase. Enter it, or add the key to "
                    "your SSH agent with ssh-add.",
                    key_path=m.key_path,
                )
            else:
                error = AuthenticationFailed(f"Cannot load SSH key {m.key_path}: {msg}")
            self._fail(error)
            raise error from exc
        except asyncssh.PermissionDenied as exc:
            error = AuthenticationFailed(
                f"The server refused every SSH key offered for {m.user or 'the configured user'}"
                f"@{m.host}. Check that your public key is in ~/.ssh/authorized_keys on the "
                "machine and that your key or agent is available."
            )
            self._fail(error)
            raise error from exc
        except (OSError, TimeoutError, asyncssh.Error) as exc:
            error = ConnectionFailed(_describe_network_error(m.host, exc))
            self._fail(error)
            raise error from exc
        self.state = ConnectionState.CONNECTED
        self.last_error = None

    async def _host_key_error(self, checker, exc: Exception) -> SSHPanelConnectionError:
        host = checker.host or self.machine.host
        port = checker.port or self.machine.port or 22
        key = await fetch_host_key(self.machine.host, self.machine.port, self.connect_timeout)
        key_type = key.get_algorithm() if key else "unknown"
        fingerprint = key.get_fingerprint("sha256") if key else "unavailable"
        if checker.had_trusted_keys:
            return HostKeyChanged(
                f"WARNING: the host key of {host} (port {port}) has CHANGED. Someone could be "
                "intercepting the connection, or the machine was reinstalled. ssh-panel will not "
                f"connect. If you trust the change, remove the old key with "
                f"`ssh-keygen -R {host if port == 22 else f'[{host}]:{port}'}` and connect again. "
                f"New fingerprint: {fingerprint}",
                host,
                port,
                key_type,
                fingerprint,
            )
        unknown = HostKeyUnknown(
            f"{host} (port {port}) is not a known host. Its {key_type} key fingerprint is "
            f"{fingerprint}. Accept it only if it matches the machine's real key.",
            host,
            port,
            key_type,
            fingerprint,
        )
        unknown.key = key  # type: ignore[attr-defined]  # needed by accept_host_key()
        return unknown

    def accept_host_key(self, error: HostKeyUnknown) -> None:
        """Trust the key from a HostKeyUnknown error. Only call after the user agreed."""
        key = getattr(error, "key", None)
        if key is None:
            raise ValueError("No host key available to accept")
        self.host_keys.accept(error.host, error.port, key)

    def _fail(self, error: SSHPanelConnectionError) -> None:
        self._conn = None
        self.state = ConnectionState.FAILED
        self.last_error = error
        self._closed.set()

    def _on_connection_lost(self, exc: Exception | None) -> None:
        if self._closing or self._conn is None:
            return  # we closed it ourselves, or connect() never finished
        self._conn = None
        if exc is None:
            self.state = ConnectionState.DISCONNECTED
        else:
            self.state = ConnectionState.FAILED
            self.last_error = ConnectionFailed(_describe_network_error(self.machine.host, exc))
        self._closed.set()

    async def wait_closed(self) -> None:
        """Return when the connection ends for any reason (lost, closed, failed)."""
        await self._closed.wait()

    async def close(self) -> None:
        self._closing = True
        conn, self._conn = self._conn, None
        if conn is not None:
            conn.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(conn.wait_closed(), 5)
        if self.state is not ConnectionState.FAILED:
            self.state = ConnectionState.DISCONNECTED
        self._closed.set()

    # ---- commands ---------------------------------------------------------------------

    def start_sftp_client(self):
        if not self.connected:
            raise ConnectionFailed(f"Not connected to {self.machine.host}")
        return self._conn.start_sftp_client()

    async def stream(self, command: str, input: str, on_output: Callable[[str], None]) -> int:
        """Stream combined output from one command channel."""
        if not self.connected:
            raise ConnectionFailed(f"Not connected to {self.machine.host}")
        async with self._conn.create_process(
            command, input=input.encode(), encoding=None, stderr=asyncssh.STDOUT
        ) as proc:
            await stream_output(proc.stdout, on_output)
            await proc.wait_closed()
            if proc.exit_status is None:
                raise ConnectionFailed(f"Command channel closed on {self.machine.host}")
            return proc.exit_status

    async def run(
        self, command: str, *, input: str | None = None, timeout: float = COMMAND_TIMEOUT
    ) -> CommandResult:
        """Run one command as the configured SSH user (FR-TERM-11). Never adds sudo."""
        if self._conn is None:
            raise ConnectionFailed(f"Not connected to {self.machine.host}")
        try:
            result = await self._conn.run(command, input=input, timeout=timeout, check=False)
        except (asyncssh.ProcessError, asyncssh.TimeoutError) as exc:
            raise ConnectionFailed(f"Command timed out on {self.machine.host}") from exc
        except (OSError, asyncssh.Error) as exc:
            error = ConnectionFailed(_describe_network_error(self.machine.host, exc))
            self._fail(error)
            raise error from exc
        return CommandResult(
            exit_status=result.exit_status,
            stdout=_as_text(result.stdout),
            stderr=_as_text(result.stderr),
        )


async def stream_output(reader, on_output: Callable[[str], None]) -> None:
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    while chunk := await reader.read(8192):
        on_output(decoder.decode(chunk))
    on_output(decoder.decode(b"", final=True))


def _as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _describe_network_error(host: str, exc: BaseException) -> str:
    if isinstance(exc, TimeoutError | asyncio.TimeoutError):
        return f"Timed out connecting to {host}"
    if isinstance(exc, ConnectionRefusedError):
        return f"{host} refused the connection (is SSH running on that port?)"
    if isinstance(exc, OSError) and exc.strerror:
        return f"Cannot reach {host}: {exc.strerror}"
    return f"Connection to {host} failed: {exc}"


async def keep_connected(
    conn: SSHConnection,
    backoff: Backoff,
    *,
    on_change=None,
    stop: asyncio.Event | None = None,
) -> SSHPanelConnectionError | None:
    """Keep ``conn`` connected, reconnecting with backoff after network failures (FR-MON-05).

    Returns the error that stopped the loop when retrying cannot help (host key or
    authentication problem), or None when ``stop`` is set. ``on_change(conn)`` is called
    after every state change; it must not block.
    """
    stop = stop or asyncio.Event()

    def notify() -> None:
        if on_change is not None:
            on_change(conn)

    while not stop.is_set():
        stop_wait = asyncio.ensure_future(stop.wait())
        try:
            await conn.connect()
        except SSHPanelConnectionError as error:
            notify()
            if not error.retryable:
                stop_wait.cancel()
                return error
        else:
            backoff.reset()
            notify()
            closed = asyncio.ensure_future(conn.wait_closed())
            await asyncio.wait({closed, stop_wait}, return_when=asyncio.FIRST_COMPLETED)
            closed.cancel()
            notify()
            if stop.is_set():
                break
        delay = backoff.next_delay()
        log.info("Reconnecting to %s in %.1f s", conn.machine.name, delay)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(asyncio.shield(stop_wait), delay)
        stop_wait.cancel()
    await conn.close()
    notify()
    return None
