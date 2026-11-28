"""Main window: overview dashboard plus one tab per machine (MON-03, MON-04)."""

from __future__ import annotations

import dataclasses
import logging

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QLabel, QMainWindow, QMessageBox, QTabWidget

from ssh_panel import __version__
from ssh_panel.config.models import ConfigError, Machine
from ssh_panel.config.settings import AppSettings
from ssh_panel.config.store import ConfigStore
from ssh_panel.history.store import Retention
from ssh_panel.monitoring.models import Health
from ssh_panel.ui.dashboard import OverviewPage
from ssh_panel.ui.dialogs import (
    ManageMachinesDialog,
    SshGuideDialog,
    ask_passphrase,
    review_host_key,
)
from ssh_panel.ui.machine_view import MachineView
from ssh_panel.ui.settings_dialog import SettingsDialog
from ssh_panel.ui.state import MachineState
from ssh_panel.ui.terminal_page import TerminalPage
from ssh_panel.ui.theme import COLORS

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(
        self,
        machines: list[Machine],
        service=None,
        store: ConfigStore | None = None,
        config_error: str | None = None,
        history=None,
        settings=None,
        settings_store=None,
        management=None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(f"ssh-panel {__version__}")
        self.resize(1200, 780)
        self.service = service
        self.store = store
        self.history = history
        self.settings = settings or AppSettings()
        self.settings_store = settings_store
        self.management = management
        self.states: dict[str, MachineState] = {}
        self.views: dict[str, MachineView] = {}
        self._series_requests: dict[int, float] = {}

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.overview = OverviewPage()
        self.overview.open_requested.connect(self.open_machine)
        self.overview.action_requested.connect(self.handle_action)
        self.tabs.addTab(self.overview, "Overview")
        self.terminals = TerminalPage()
        self.terminals.external_command = self.settings.external_terminal
        self.tabs.addTab(self.terminals, "Terminals")
        self.setCentralWidget(self.tabs)

        self.config_note = QLabel(config_error or "")
        self.config_note.setObjectName("statusNote")
        self.config_note.setStyleSheet(f"color: {COLORS['error']};")
        self.statusBar().addWidget(self.config_note)
        self._build_menus()

        if history is not None:
            history.series_ready.connect(self._on_series)
            history.disks_ready.connect(self._on_disks)
            history.latest_ready.connect(self._on_latest)
        if service is not None:
            service.snapshot.connect(self._on_snapshot)
            service.static_info.connect(self._on_static)
            service.status.connect(self._on_status)
            service.processes.connect(self._on_processes)
        self._apply_machines(machines)

    # ---- menus ------------------------------------------------------------------------

    def _build_menus(self) -> None:
        machines = self.menuBar().addMenu("&Machines")
        manage = QAction("&Manage machines…", self)
        manage.setShortcut(QKeySequence("Ctrl+M"))
        manage.triggered.connect(self.manage_machines)
        machines.addAction(manage)
        settings = QAction("&Settings…", self)
        settings.setShortcut(QKeySequence("Ctrl+,"))
        settings.triggered.connect(self.edit_settings)
        machines.addAction(settings)
        machines.addSeparator()
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        machines.addAction(quit_action)
        view = self.menuBar().addMenu("&View")
        overview = QAction("&Overview", self)
        overview.setShortcut(QKeySequence("Ctrl+0"))
        overview.triggered.connect(lambda: self.tabs.setCurrentIndex(0))
        view.addAction(overview)
        terminals = QAction("&Terminals", self)
        terminals.setShortcut(QKeySequence("Ctrl+T"))
        terminals.triggered.connect(lambda: self.tabs.setCurrentWidget(self.terminals))
        view.addAction(terminals)
        help_menu = self.menuBar().addMenu("&Help")
        guide = QAction("&SSH setup guide", self)
        guide.triggered.connect(lambda: SshGuideDialog(self).exec())
        help_menu.addAction(guide)

    # ---- machines ---------------------------------------------------------------------

    def _apply_machines(self, machines: list[Machine]) -> None:
        old = self.states
        self.states = {}
        for m in machines:
            prev = old.get(m.id)
            state = MachineState(m)
            if prev is not None and prev.machine == m:
                state = prev
            self.states[m.id] = state
        for machine_id in list(self.views):
            if machine_id not in self.states or self.states[machine_id] is not old.get(machine_id):
                self._close_view(machine_id)
        self.overview.set_machines(list(self.states.values()))
        self.terminals.set_machines(machines)
        for m in machines:
            self._open_view(m.id, focus=False)
        self.statusBar().showMessage(f"{len(machines)} machine(s)")

    def _open_view(self, machine_id: str, focus: bool) -> None:
        view = self.views.get(machine_id)
        if view is None:
            state = self.states[machine_id]
            view = MachineView(state, management=self.management)
            view.processes_requested.connect(self._request_processes)
            view.action_requested.connect(self.handle_action)
            view.terminal_requested.connect(self.open_terminal)
            view.external_terminal_requested.connect(self.open_external_terminal)
            view.terminal_script_requested.connect(self.open_terminal_script)
            view.commands.set_saved(self.settings.saved_commands)
            view.commands.saved_changed.connect(self.set_saved_commands)
            view.history.series_requested.connect(self._request_series)
            view.history.disks_requested.connect(self._request_disks)
            self.views[machine_id] = view
            self.tabs.addTab(view, state.machine.name)
        if focus:
            self.tabs.setCurrentWidget(view)

    def _close_view(self, machine_id: str) -> None:
        view = self.views.pop(machine_id, None)
        if view is not None:
            self.tabs.removeTab(self.tabs.indexOf(view))
            view.deleteLater()

    def open_machine(self, machine_id: str) -> None:
        if machine_id in self.states:
            self._open_view(machine_id, focus=True)

    def open_terminal(self, machine_id: str):
        state = self.states.get(machine_id)
        if state is None:
            return None
        session = self.terminals.open_session(state.machine)
        self.tabs.setCurrentWidget(self.terminals)
        return session

    def open_terminal_script(self, machine_id: str, script: str, title: str):
        """One-off terminal session, e.g. a sudo command the user chose to run (TD-020)."""
        state = self.states.get(machine_id)
        if state is None:
            return None
        session = self.terminals.open_session(state.machine, script=script, title=title)
        self.tabs.setCurrentWidget(self.terminals)
        return session

    def set_saved_commands(self, saved: list) -> None:
        new = dataclasses.replace(self.settings, saved_commands=list(saved))
        try:
            if self.settings_store is not None:
                self.settings_store.save(new)
        except (ConfigError, OSError) as exc:
            QMessageBox.critical(self, "Could not save", str(exc))
            return
        self.settings = new
        for view in self.views.values():
            view.commands.set_saved(new.saved_commands)

    def open_external_terminal(self, machine_id: str) -> None:
        state = self.states.get(machine_id)
        if state is not None:
            self.terminals.open_external(state.machine)

    def edit_settings(self) -> None:
        dlg = SettingsDialog(self.settings, self)
        if not dlg.exec():
            return
        try:
            if self.settings_store is not None:
                self.settings_store.save(dlg.settings)
        except (ConfigError, OSError) as exc:
            QMessageBox.critical(self, "Could not save", str(exc))
            return
        self.settings = dlg.settings
        self.terminals.external_command = self.settings.external_terminal
        if self.service is not None:
            self.service.interval = self.settings.poll_interval_s
        if self.history is not None:
            self.history.set_retention(retention_from(self.settings))

    # ---- history -------------------------------------------------------------------------

    def _request_series(self, machine_id: str, window_s: float) -> None:
        if self.history is not None:
            self._series_requests[self.history.request_series(machine_id, window_s)] = window_s

    def _request_disks(self, machine_id: str, window_s: float) -> None:
        if self.history is not None:
            self.history.request_disks(machine_id, window_s)

    def _on_series(self, request_id: int, machine_id: str, series) -> None:
        window_s = self._series_requests.pop(request_id, None)
        view = self.views.get(machine_id)
        if view is not None and window_s == view.history.window_s:
            view.history.set_series(series)

    def _on_disks(self, _request_id: int, machine_id: str, disks) -> None:
        view = self.views.get(machine_id)
        if view is not None:
            view.history.set_disks(disks)

    def _on_latest(self, latest: dict) -> None:
        for machine_id, values in latest.items():
            state = self.states.get(machine_id)
            if state is not None and state.snapshot is None:
                state.last_known = values
                self._refresh(machine_id)

    def manage_machines(self) -> None:
        dlg = ManageMachinesDialog([s.machine for s in self.states.values()], self)
        if not dlg.exec():
            return
        try:
            if self.store is not None:
                self.store.save_machines(dlg.machines)
        except (ConfigError, OSError) as exc:
            QMessageBox.critical(self, "Could not save", str(exc))
            return
        self.config_note.setText("")
        self._apply_machines(dlg.machines)
        if self.service is not None:
            self.service.set_machines(dlg.machines)

    # ---- user actions for needs-attention machines --------------------------------------

    def handle_action(self, machine_id: str) -> None:
        state = self.states.get(machine_id)
        if state is None or self.service is None:
            return
        action = state.status.action
        if action in ("host_key_unknown", "host_key_changed"):
            if review_host_key(self, state.machine, state.status):
                self.service.accept_host_key(machine_id)
        elif action == "passphrase":
            passphrase = ask_passphrase(self, state.machine)
            if passphrase:
                self.service.set_passphrase(machine_id, passphrase)
        else:
            self.service.retry_now(machine_id)

    # ---- service signals (queued onto the GUI thread) -----------------------------------

    def _refresh(self, machine_id: str) -> None:
        state = self.states.get(machine_id)
        if state is None:
            return
        self.overview.update_state(state)
        view = self.views.get(machine_id)
        if view is not None:
            view.update_state(state)
            index = self.tabs.indexOf(view)
            dot = {Health.ONLINE: "", Health.NEEDS_ACTION: " ⚠"}.get(state.status.health, " …")
            self.tabs.setTabText(index, state.machine.name + dot)

    def _on_snapshot(self, machine_id: str, snapshot) -> None:
        if machine_id in self.states:
            self.states[machine_id].snapshot = snapshot
            self._refresh(machine_id)

    def _on_static(self, machine_id: str, info) -> None:
        if machine_id in self.states:
            self.states[machine_id].static = info
            self._refresh(machine_id)

    def _on_status(self, machine_id: str, status) -> None:
        state = self.states.get(machine_id)
        if state is None or status.health is Health.STOPPED and machine_id not in self.states:
            return
        state.status = status
        self._refresh(machine_id)

    def _on_processes(self, machine_id: str, procs) -> None:
        view = self.views.get(machine_id)
        if view is not None:
            view.set_processes(procs)

    def _request_processes(self, machine_id: str) -> None:
        if self.service is not None:
            self.service.request_processes(machine_id)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.terminals.close_all()
        if self.service is not None:
            self.service.stop()
        if self.history is not None:
            self.history.stop()
        super().closeEvent(event)


def retention_from(settings: AppSettings) -> Retention:
    return Retention(
        settings.history_raw_hours, settings.history_minute_days, settings.history_quarter_days
    )
