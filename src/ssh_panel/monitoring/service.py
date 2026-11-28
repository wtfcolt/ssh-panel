"""MonitorService: one background thread running an asyncio loop, one task per machine
(TD-015, FR-MON-04/05).

The GUI thread never does I/O. It calls the thread-safe public methods below and
receives results through Qt signals, which Qt delivers to GUI-thread receivers as
queued events. A machine that hangs or fails only affects its own task.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
import time

from PySide6.QtCore import QObject, Signal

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
from ssh_panel.connections.ssh import SSHConnection
from ssh_panel.monitoring.collectors import LocalCollector, SSHCollector
from ssh_panel.monitoring.models import Health, MachineStatus

log = logging.getLogger(__name__)

DEFAULT_INTERVAL = 2.0  # seconds (proposal for Q-04; configurable later in HIST-03)


class MonitorService(QObject):
    snapshot = Signal(str, object)  # machine id, Snapshot
    static_info = Signal(str, object)  # machine id, StaticInfo
    status = Signal(str, object)  # machine id, MachineStatus
    processes = Signal(str, object)  # machine id, list[ProcessInfo] or str (error)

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
        self._pending_host_key: HostKeyUnknown | None = None
        self._conn: SSHConnection | None = None
        self._collector: LocalCollector | SSHCollector | None = None
        self._online = False

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name=f"machine-{self.machine.name}")

    async def stop(self) -> None:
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
