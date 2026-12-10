"""ManagementService: explicit actions on one machine (PHASE-05, TD-020).

Builds scripts with :mod:`ssh_panel.management.commands`, runs them through the
monitor's per-machine connection (``MonitorService.run_script``) and turns the raw
results into typed outcomes. Results arrive on the GUI thread as
``finished(request_id, machine_id, payload)``; callers keep the ids they asked for.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from ssh_panel.management import commands as c

log = logging.getLogger(__name__)

SERVICE_TIMEOUT = 30.0
LOG_TIMEOUT = 30.0
CUSTOM_TIMEOUT = 120.0


class ManagementService(QObject):
    # request id, machine id, payload (Outcome, list[ServiceInfo], (entries, note),
    # CommandResult, or str for an error)
    finished = Signal(int, str, object)
    output = Signal(int, str, str)

    def __init__(self, monitor, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.monitor = monitor
        self._pending: dict[int, Callable] = {}
        monitor.command_done.connect(self._on_done)
        monitor.command_output.connect(self.output)

    def _run(
        self, machine_id: str, script: str, timeout: float, parse: Callable, **options
    ) -> int:
        def wrapped(result):
            return result if isinstance(result, str) else parse(result)

        request_id = self.monitor.run_script(machine_id, script, timeout, **options)
        self._pending[request_id] = wrapped
        return request_id

    def _on_done(self, request_id: int, machine_id: str, result) -> None:
        parse = self._pending.pop(request_id, None)
        if parse is None:
            return
        try:
            payload = parse(result)
        except Exception as exc:  # noqa: BLE001 - a parser bug must not break the UI
            log.exception("Could not parse management result")
            payload = f"Could not read the result: {exc}"
        self.finished.emit(request_id, machine_id, payload)

    # ---- actions ------------------------------------------------------------------------

    def end_process(self, machine_id: str, pid: int, name: str, force: bool = False) -> int:
        return self._run(
            machine_id,
            c.end_process_script(pid, force),
            c.END_WAIT_S + 15,
            lambda r: c.parse_end_process(pid, name, r.exit_status, r.stdout, r.stderr),
        )

    def list_services(self, machine_id: str) -> int:
        return self._run(
            machine_id, c.SERVICES_SCRIPT, SERVICE_TIMEOUT, lambda r: c.parse_services(r.stdout)
        )

    def service_action(self, machine_id: str, unit: str, action: str) -> int:
        return self._run(
            machine_id,
            c.service_action_script(unit, action),
            SERVICE_TIMEOUT + 60,  # a stop can take up to systemd's default 90 s
            lambda r: c.parse_service_action(unit, action, r.exit_status, r.stdout, r.stderr),
        )

    def journal(
        self, machine_id: str, unit: str | None, max_priority: int | None, lines: int
    ) -> int:
        return self._run(
            machine_id,
            c.journal_script(unit, max_priority, lines),
            LOG_TIMEOUT,
            lambda r: c.parse_journal(r.stdout, r.stderr),
        )

    def run_custom(self, machine_id: str, command: str, *, stream: bool = False) -> int:
        options = {"output_limit": c.MAX_OUTPUT} if stream else {}
        return self._run(
            machine_id, c.custom_script(command), CUSTOM_TIMEOUT, lambda r: r, **options
        )
