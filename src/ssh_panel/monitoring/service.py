"""MonitorService: one background thread running an asyncio loop, one task per machine
(TD-015, FR-MON-04/05).

The GUI thread never does I/O. It calls the thread-safe public methods below and
receives results through Qt signals, which Qt delivers to GUI-thread receivers as
queued events. A machine that hangs or fails only affects its own task.
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import logging
import os
import signal
import threading
import time

from PySide6.QtCore import QObject, QTimer, Signal

from ssh_panel.config.models import Machine, MachineKind
from ssh_panel.connections.backoff import Backoff
from ssh_panel.connections.errors import (
    AuthenticationFailed,
    HostKeyChanged,
    HostKeyUnknown,
    PassphraseRequired,
    SSHPanelConnectionError,
)
from ssh_panel.connections.hostkeys import HostKeyStore
from ssh_panel.connections.ssh import CommandResult, SSHConnection, stream_output
from ssh_panel.monitoring.collectors import LocalCollector, SSHCollector
from ssh_panel.monitoring.models import Health, MachineStatus

log = logging.getLogger(__name__)

DEFAULT_INTERVAL = 2.0  # seconds (proposal for Q-04; configurable later in HIST-03)


class MonitorService(QObject):
    snapshot = Signal(str, object)  # machine id, Snapshot
    static_info = Signal(str, object)  # machine id, StaticInfo
    status = Signal(str, object)  # machine id, MachineStatus
    processes = Signal(str, object)  # machine id, list[ProcessInfo] or str (error)
    # request id, machine id, CommandResult or str (error). Only for explicit management
    # actions (TD-020); monitoring itself never uses it.
    command_done = Signal(int, str, object)
    command_output = Signal(int, str, str)
    sftp_done = Signal(int, str, object)

    def __init__(
        self,
        host_keys: HostKeyStore | None = None,
        *,
        interval: float = DEFAULT_INTERVAL,
        ssh_config: list[str] | None = None,
        backoff_factory=Backoff,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.host_keys = host_keys or HostKeyStore()
        self.interval = interval
        self.ssh_config = ssh_config
        self.backoff_factory = backoff_factory
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._workers: dict[str, _MachineWorker] = {}
        self._ready = threading.Event()
        self._request_ids = itertools.count(1)

    # ---- lifecycle (GUI thread) -----------------------------------------------------------

    def start(self, machines: list[Machine]) -> None:
        if self._thread is not None:
            raise RuntimeError("MonitorService already started")
        self._thread = threading.Thread(
            target=self._run_loop, name="ssh-panel-monitor", daemon=True
        )
        self._thread.start()
        self._ready.wait(5)
        self.set_machines(machines)

    def stop(self, timeout: float = 5.0) -> None:
        loop, thread = self._loop, self._thread
        if loop is None or thread is None:
            return
        fut = asyncio.run_coroutine_threadsafe(self._stop_all(), loop)
        with contextlib.suppress(Exception):
            fut.result(timeout)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(timeout)
        self._thread = None
        self._loop = None

    def _run_loop(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        self._ready.set()
        try:
            loop.run_forever()
        finally:
            with contextlib.suppress(Exception):
                loop.run_until_complete(loop.shutdown_asyncgens())
            loop.close()

    def _submit(self, coro) -> None:
        if self._loop is None:
            coro.close()
            return
        asyncio.run_coroutine_threadsafe(coro, self._loop)

    # ---- thread-safe public API --------------------------------------------------------

    def set_machines(self, machines: list[Machine]) -> None:
        """Start, stop, or restart workers so they match ``machines``."""
        self._submit(self._set_machines(list(machines)))

    def accept_host_key(self, machine_id: str) -> None:
        """The user accepted the fingerprint shown for an unknown host."""
        self._submit(self._call(machine_id, "accept_host_key"))

    def set_passphrase(self, machine_id: str, passphrase: str) -> None:
        self._submit(self._call(machine_id, "set_passphrase", passphrase))

    def retry_now(self, machine_id: str) -> None:
        self._submit(self._call(machine_id, "wake"))

    def request_processes(self, machine_id: str) -> None:
        self._submit(self._call(machine_id, "send_processes"))

    def run_script(
        self, machine_id: str, script: str, timeout: float = 30.0, *, output_limit: int = 0
    ) -> int:
        """Run ``script`` with ``sh -s`` on the machine as the configured user, once.

        Used only by management actions the user asked for. Never adds sudo. The result
        arrives as ``command_done(request_id, machine_id, CommandResult | str)``.
        With a positive ``output_limit``, combined output arrives through ``command_output``
        up to that many characters and the final result carries the exit status.
        """
        return self._request(
            machine_id, self.command_done, "run_script", script, timeout, output_limit
        )

    def run_sftp(self, machine_id: str, operation) -> int:
        """Run a file operation on a separate channel of the authenticated SSH connection."""
        return self._request(machine_id, self.sftp_done, "run_sftp", operation)

    def _request(self, machine_id, done, method, *args) -> int:
        request_id = next(self._request_ids)
        if self._loop is None:
            # Deliver later, like a real result, so callers can register the id first.
            QTimer.singleShot(
                0,
                lambda: done.emit(request_id, machine_id, "Monitoring is not running"),
            )
        else:
            self._submit(self._run_request(request_id, machine_id, done, method, args))
        return request_id

    async def _run_request(self, request_id, machine_id, done, method, args) -> None:
        worker = self._workers.get(machine_id)
        if worker is None:
            done.emit(request_id, machine_id, "Unknown machine")
            return
        task = asyncio.current_task()
        worker.requests.add(task)
        try:
            result = await getattr(worker, method)(request_id, *args)
        except asyncio.CancelledError:
            done.emit(request_id, machine_id, "Machine connection was stopped")
            raise
        finally:
            worker.requests.discard(task)
        done.emit(request_id, machine_id, result)

    # ---- worker-thread side --------------------------------------------------------------

    async def _call(self, machine_id: str, method: str, *args) -> None:
        worker = self._workers.get(machine_id)
        if worker is not None:
            result = getattr(worker, method)(*args)
            if asyncio.iscoroutine(result):
                await result

    async def _set_machines(self, machines: list[Machine]) -> None:
        wanted = {m.id: m for m in machines}
        for machine_id in list(self._workers):
            worker = self._workers[machine_id]
            if machine_id not in wanted or worker.machine != wanted[machine_id]:
                del self._workers[machine_id]
                await worker.stop()
        for machine_id, machine in wanted.items():
            if machine_id not in self._workers:
                worker = _MachineWorker(self, machine)
                self._workers[machine_id] = worker
                worker.start()

    async def _stop_all(self) -> None:
        workers, self._workers = list(self._workers.values()), {}
        await asyncio.gather(*(w.stop() for w in workers), return_exceptions=True)


class _MachineWorker:
    """Runs on the service's event loop. Owns one machine's collector and connection."""

    def __init__(self, service: MonitorService, machine: Machine) -> None:
        self.service = service
        self.machine = machine
        self.id = machine.id
        self._wake = asyncio.Event()
        self._task: asyncio.Task | None = None
        self.requests: set[asyncio.Task] = set()
        self._pending_host_key: HostKeyUnknown | None = None
        self._conn: SSHConnection | None = None
        self._collector: LocalCollector | SSHCollector | None = None
        self._online = False

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name=f"machine-{self.machine.name}")

    async def stop(self) -> None:
        requests = list(self.requests)
        for task in requests:
            task.cancel()
        await asyncio.gather(*requests, return_exceptions=True)
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._task
        if self._conn is not None:
            with contextlib.suppress(Exception):
                await self._conn.close()
        self._emit_status(MachineStatus(Health.STOPPED))

    # ---- signals ------------------------------------------------------------------------

    def _emit_status(self, status: MachineStatus) -> None:
        self.service.status.emit(self.id, status)

    # ---- user actions -------------------------------------------------------------------

    def wake(self) -> None:
        self._wake.set()

    def accept_host_key(self) -> None:
        if self._pending_host_key is not None and self._conn is not None:
            self._conn.accept_host_key(self._pending_host_key)
            self._pending_host_key = None
            self.wake()

    def set_passphrase(self, passphrase: str) -> None:
        if self._conn is not None:
            self._conn.set_passphrase(passphrase)
            self.wake()

    async def send_processes(self) -> None:
        if not self._online or self._collector is None:
            self.service.processes.emit(self.id, "Machine is not connected")
            return
        try:
            procs = await asyncio.wait_for(self._collector.processes(), 15)
        except Exception as exc:  # noqa: BLE001 - reported to the UI, never fatal
            self.service.processes.emit(self.id, f"Could not read processes: {exc}")
            return
        self.service.processes.emit(self.id, procs)

    async def run_script(
        self, request_id: int, script: str, timeout: float, output_limit: int
    ) -> CommandResult | str:
        output = []
        remaining = output_limit
        scheduled = None

        def flush() -> None:
            nonlocal scheduled
            scheduled = None
            if output:
                self.service.command_output.emit(request_id, self.id, "".join(output))
                output.clear()

        def on_output(chunk: str) -> None:
            nonlocal remaining, scheduled
            if not chunk or remaining < 0:
                return
            output.append(chunk[:remaining])
            if len(chunk) > remaining:
                output.append(f"\n… output cut at {output_limit:,} characters")
            remaining -= len(chunk)
            if scheduled is None:
                scheduled = asyncio.get_running_loop().call_later(0.04, flush)

        try:
            if self.machine.kind is MachineKind.LOCAL:
                async with asyncio.timeout(timeout):
                    return await _run_local_script(script, on_output if output_limit else None)
            if not self._online or self._conn is None:
                return f"{self.machine.name} is not connected"
            if output_limit:
                async with asyncio.timeout(timeout):
                    status = await self._conn.stream("sh -s", script, on_output)
                return CommandResult(status, "", "")
            return await self._conn.run("sh -s", input=script, timeout=timeout)
        except TimeoutError:
            return f"The command did not finish within {timeout:.0f} s"
        except Exception as exc:  # noqa: BLE001 - reported to the UI, never fatal
            return f"Could not run the command: {exc}"
        finally:
            if scheduled is not None:
                scheduled.cancel()
                flush()

    async def run_sftp(self, _request_id: int, operation):
        if self._conn is None or not self._conn.connected:
            return f"{self.machine.name} is not connected over SSH"
        try:
            async with self._conn.start_sftp_client() as client:
                return await operation(client)
        except Exception as exc:  # noqa: BLE001 - SFTP failures are isolated from monitoring
            return f"File operation failed: {exc}"

    # ---- main loops ---------------------------------------------------------------------

    async def _sleep(self, seconds: float) -> None:
        """Sleep, but return early if the user acts (accept key, passphrase, retry)."""
        self._wake.clear()
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._wake.wait(), max(0.0, seconds))

    async def _run(self) -> None:
        try:
            if self.machine.kind is MachineKind.LOCAL:
                await self._run_local()
            else:
                await self._run_ssh()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - must never take down other machines
            log.exception("Monitoring of %s stopped", self.machine.name)
            self._emit_status(MachineStatus(Health.STOPPED, f"Internal error: {exc}"))

    async def _poll_forever(self) -> None:
        while True:
            interval = self.service.interval  # may be changed from Settings at any time
            started = time.monotonic()
            snap = await asyncio.wait_for(self._collector.collect(), max(10.0, interval * 3))
            self.service.snapshot.emit(self.id, snap)
            await self._sleep(interval - (time.monotonic() - started))

    async def _run_local(self) -> None:
        self._collector = LocalCollector()
        self.service.static_info.emit(self.id, await self._collector.static_info())
        self._online = True
        self._emit_status(MachineStatus(Health.ONLINE))
        while True:
            try:
                await self._poll_forever()
            except (OSError, TimeoutError) as exc:
                log.warning("Local collection failed: %s", exc)
                await self._sleep(self.service.interval)

    async def _run_ssh(self) -> None:
        self._conn = SSHConnection(
            self.machine, self.service.host_keys, ssh_config=self.service.ssh_config
        )
        collector = SSHCollector(self._conn)
        self._collector = collector
        backoff = self.service.backoff_factory()
        while True:
            self._online = False
            self._emit_status(
                MachineStatus(Health.CONNECTING, f"Connecting to {self.machine.host}")
            )
            try:
                await self._conn.connect()
                collector.reset_rates()
                self.service.static_info.emit(self.id, await collector.static_info())
                self._online = True
                backoff.reset()
                self._emit_status(MachineStatus(Health.ONLINE))
                await self._poll_forever()
            except SSHPanelConnectionError as error:
                await self._conn.close()
                if error.retryable:
                    delay = backoff.next_delay()
                    self._emit_status(
                        MachineStatus(Health.RECONNECTING, str(error), retry_in_s=delay)
                    )
                    await self._sleep(delay)
                else:
                    self._emit_status(self._needs_action(error))
                    self._wake.clear()
                    await self._wake.wait()  # until the user accepts, enters, or retries
            except TimeoutError:
                await self._conn.close()
                delay = backoff.next_delay()
                self._emit_status(MachineStatus(
                    Health.RECONNECTING, f"{self.machine.host} stopped responding",
                    retry_in_s=delay))  # fmt: skip
                await self._sleep(delay)
            finally:
                self._online = False

    def _needs_action(self, error: SSHPanelConnectionError) -> MachineStatus:
        if isinstance(error, HostKeyUnknown):
            self._pending_host_key = error
            return MachineStatus(
                Health.NEEDS_ACTION,
                str(error),
                action="host_key_unknown",
                fingerprint=error.fingerprint,
                key_type=error.key_type,
            )
        if isinstance(error, HostKeyChanged):
            return MachineStatus(
                Health.NEEDS_ACTION,
                str(error),
                action="host_key_changed",
                fingerprint=error.fingerprint,
                key_type=error.key_type,
            )
        if isinstance(error, PassphraseRequired):
            return MachineStatus(Health.NEEDS_ACTION, str(error), action="passphrase")
        if isinstance(error, AuthenticationFailed):
            return MachineStatus(Health.NEEDS_ACTION, str(error), action="auth")
        return MachineStatus(Health.NEEDS_ACTION, str(error), action="other")


async def _run_local_script(script: str, on_output=None) -> CommandResult:
    proc = await asyncio.create_subprocess_exec(
        "sh", "-s",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT if on_output else asyncio.subprocess.PIPE,
        env={**os.environ, "LC_ALL": "C"},
        start_new_session=True,  # no controlling terminal: sudo cannot prompt here
    )  # fmt: skip
    try:
        if on_output is not None:
            proc.stdin.write(script.encode())
            proc.stdin.close()
            await stream_output(proc.stdout, on_output)
            return CommandResult(await proc.wait(), "", "")
        out, err = await proc.communicate(script.encode())
    except asyncio.CancelledError:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        await proc.communicate()
        raise
    return CommandResult(
        proc.returncode,
        out.decode("utf-8", errors="replace"),
        err.decode("utf-8", errors="replace"),
    )
