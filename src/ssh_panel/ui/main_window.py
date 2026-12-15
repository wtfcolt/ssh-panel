"""Main window: overview dashboard plus one tab per machine (MON-03, MON-04)."""

from __future__ import annotations

import dataclasses
import logging
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QTabWidget,
)

from ssh_panel import __version__
from ssh_panel.alerts.engine import AlertEngine, Rules
from ssh_panel.config.backup import export_text, parse_backup
from ssh_panel.config.models import ConfigError, Machine, MachineKind
from ssh_panel.config.paths import AppPaths
from ssh_panel.config.settings import AppSettings
from ssh_panel.config.store import ConfigStore
from ssh_panel.connections.hostkeys import HostKeyStore
from ssh_panel.history.store import Retention
from ssh_panel.management.commands import terminal_script
from ssh_panel.monitoring.models import Health
from ssh_panel.ui.dashboard import OverviewPage
from ssh_panel.ui.diagnostics_dialog import DiagnosticsDialog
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
from ssh_panel.ui.tray import Tray, app_icon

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
        tray: Tray | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(f"ssh-panel {__version__}")
        self.setWindowIcon(app_icon())
        self.resize(1200, 780)
        self.service = service
        self.store = store
        self.history = history
        self.settings = settings or AppSettings()
        self.settings_store = settings_store
        self.management = management
        self.alerts = AlertEngine(Rules.from_settings(self.settings))
        self.tray = tray
        self._quitting = False
        self._told_about_tray = False
        if tray is not None:
            tray.show_requested.connect(self.show_from_tray)
            tray.quit_requested.connect(self.quit)
        self.states: dict[str, MachineState] = {}
        self.views: dict[str, MachineView] = {}
        self._series_requests: dict[int, float] = {}
        self._disk_requests: dict[int, float] = {}

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.overview = OverviewPage()
        self.overview.open_requested.connect(self.open_machine)
        self.overview.action_requested.connect(self.handle_action)
        self.overview.set_layout(self.settings.card_order, self.settings.hidden_cards)
        self.overview.layout_changed.connect(self._save_layout)
        self.tabs.addTab(self.overview, "Overview")
        self.terminals = TerminalPage()
        self.terminals.external_command = self.settings.external_terminal
        self.terminals.ssh_keepalive = self.settings.ssh_keepalive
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
        # Offline alerts wait for a grace period, so check now and then.
        self._alert_timer = QTimer(self)
        self._alert_timer.setInterval(5000)
        self._alert_timer.timeout.connect(self._alert_tick)
        self._alert_timer.start()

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
        export = QAction("&Export backup…", self)
        export.triggered.connect(self.export_backup)
        machines.addAction(export)
        import_ = QAction("&Import backup…", self)
        import_.triggered.connect(self.import_backup)
        machines.addAction(import_)
        machines.addSeparator()
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.quit)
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
        update = QAction("&Update ssh-panel…", self)
        update.triggered.connect(self.update_app)
        help_menu.addAction(update)
        about = QAction("&About", self)
        about.triggered.connect(self.about)
        help_menu.addAction(about)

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
        for machine_id, prev in old.items():
            if self.states.get(machine_id) is not prev:
                self.alerts.forget(machine_id)
        self.overview.set_machines(list(self.states.values()))
        self.terminals.set_machines(machines)
        for m in machines:
            self._open_view(m.id, focus=False)
        self.statusBar().showMessage(f"{len(machines)} machine(s)")
        self._update_tray()

    def _open_view(self, machine_id: str, focus: bool) -> None:
        view = self.views.get(machine_id)
        if view is None:
            state = self.states[machine_id]
            view = MachineView(state, management=self.management, monitor=self.service)
            view.processes_requested.connect(self._request_processes)
            view.action_requested.connect(self.handle_action)
            view.terminal_requested.connect(self.open_terminal)
            view.external_terminal_requested.connect(self.open_external_terminal)
            view.terminal_script_requested.connect(self.open_terminal_script)
            view.diagnose_requested.connect(self.diagnose)
            view.commands.set_saved(self.settings.saved_commands)
            view.commands.ssh_keepalive = self.settings.ssh_keepalive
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
            view.commands.close_all()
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

    def diagnose(self, machine_id: str) -> DiagnosticsDialog | None:
        state = self.states.get(machine_id)
        if state is None:
            return None
        host_keys = self.service.host_keys if self.service is not None else HostKeyStore()
        ssh_config = self.service.ssh_config if self.service is not None else None
        dlg = DiagnosticsDialog(state.machine, host_keys, ssh_config, self)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dlg.show()
        return dlg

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
        self._apply_settings(dlg.settings)

    def _apply_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.terminals.external_command = self.settings.external_terminal
        self.terminals.ssh_keepalive = settings.ssh_keepalive
        for session in self.terminals.sessions():
            session.ssh_keepalive = settings.ssh_keepalive
        for view in self.views.values():
            view.commands.ssh_keepalive = settings.ssh_keepalive
        if self.service is not None:
            self.service.interval = self.settings.poll_interval_s
        if self.history is not None:
            self.history.set_retention(retention_from(self.settings))
        self.alerts.set_rules(Rules.from_settings(self.settings))

    def _save_layout(self, order: list, hidden: list) -> None:
        self._update_settings(card_order=list(order), hidden_cards=list(hidden))

    def _update_settings(self, **changes) -> bool:
        new = dataclasses.replace(self.settings, **changes)
        try:
            if self.settings_store is not None:
                self.settings_store.save(new)
        except (ConfigError, OSError) as exc:
            QMessageBox.critical(self, "Could not save", str(exc))
            return False
        self.settings = new
        return True

    # ---- alerts (ALRT-01/02) -------------------------------------------------------------

    def _handle_alerts(self, machine_id: str, alerts) -> None:
        state = self.states.get(machine_id)
        if state is None or not alerts:
            return
        for a in alerts:
            if a.severity == "warning":
                state.alerts[a.key] = a.title.split(": ", 1)[-1]
            else:
                state.alerts.pop(a.key, None)
            log.info("Alert %s: %s %s", a.severity, a.title, a.body)
            if self.tray is not None:
                self.tray.notify(a.title, a.body, warning=a.severity == "warning")
        self._refresh(machine_id)
        self._update_tray()

    def _alert_tick(self) -> None:
        now = time.time()
        for machine_id, state in list(self.states.items()):
            self._handle_alerts(machine_id, self.alerts.tick(machine_id, state.machine.name, now))

    def _update_tray(self) -> None:
        if self.tray is None:
            return
        problems = [s for s in self.states.values() if s.alerts]
        if problems:
            tip = "ssh-panel: " + "; ".join(
                f"{s.machine.name}: {', '.join(s.alerts.values())}" for s in problems
            )
        else:
            tip = f"ssh-panel: {len(self.states)} machine(s), no alerts"
        self.tray.set_state(len(problems), tip)

    # ---- tray (ALRT-07) ----------------------------------------------------------------

    def show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit(self) -> None:
        self._quitting = True
        self.close()

    # ---- history -------------------------------------------------------------------------

    def _request_series(self, machine_id: str, window_s: float) -> None:
        if self.history is not None:
            self._series_requests[self.history.request_series(machine_id, window_s)] = window_s

    def _request_disks(self, machine_id: str, window_s: float) -> None:
        if self.history is not None:
            self._disk_requests[self.history.request_disks(machine_id, window_s)] = window_s

    def _on_series(self, request_id: int, machine_id: str, series) -> None:
        window_s = self._series_requests.pop(request_id, None)
        view = self.views.get(machine_id)
        if view is not None and window_s == view.history.window_s:
            view.history.set_series(series)

    def _on_disks(self, request_id: int, machine_id: str, disks) -> None:
        window_s = self._disk_requests.pop(request_id, None)
        view = self.views.get(machine_id)
        if view is not None and window_s == view.history.window_s:
            view.history.set_disks(disks)

    def _on_latest(self, latest: dict) -> None:
        for machine_id, values in latest.items():
            state = self.states.get(machine_id)
            if state is not None and state.snapshot is None:
                state.last_known = values
                self._refresh(machine_id)

    # ---- install and update (PKG-01/02) ----------------------------------------------

    def update_app(self) -> None:
        """Run ssh-panel-update in an embedded terminal, so progress and errors are visible
        and a slow download is never cut off."""
        source = AppPaths.default().data_dir / "source"
        if not source.exists():
            QMessageBox.information(
                self,
                "Update ssh-panel",
                "This copy was not installed with scripts/install.sh, so it cannot update "
                "itself. In the source folder run:  git pull  and then  ./scripts/install.sh",
            )
            return
        repo = source.read_text(encoding="utf-8").strip()
        machine = Machine(name="This computer", kind=MachineKind.LOCAL, id="__update__")
        script = terminal_script([f"{repo}/scripts/install.sh", "--update"])
        self.terminals.open_session(machine, script=script, title="update ssh-panel")
        self.tabs.setCurrentWidget(self.terminals)
        self.statusBar().showMessage("When the update finishes, quit and start ssh-panel again.")

    def about(self) -> None:
        QMessageBox.about(
            self,
            "About ssh-panel",
            f"<b>ssh-panel {__version__}</b><br>Monitor and manage Linux machines: this "
            "computer directly, others over SSH with nothing installed on them.<br><br>"
            "License: GPL-3.0.",
        )

    # ---- backup (ALRT-06) ---------------------------------------------------------------

    def export_backup(self, path: str | None = None) -> None:
        if path is None:
            path, _ = QFileDialog.getSaveFileName(
                self, "Export backup", "ssh-panel-backup.json", "JSON files (*.json)"
            )
        if not path:
            return
        text = export_text([s.machine for s in self.states.values()], self.settings)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            QMessageBox.critical(self, "Could not export", str(exc))
            return
        self.statusBar().showMessage(f"Exported {len(self.states)} machine(s) to {path}", 8000)

    def import_backup(self, path: str | None = None, ask: bool = True) -> bool:
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self, "Import backup", "", "JSON files (*.json);;All files (*)"
            )
        if not path:
            return False
        try:
            with open(path, encoding="utf-8") as fh:
                machines, settings = parse_backup(fh.read())
        except (OSError, ConfigError) as exc:
            QMessageBox.critical(self, "Could not import", str(exc))
            return False
        if (
            ask
            and QMessageBox.question(
                self,
                "Import backup",
                f"Replace your {len(self.states)} machine(s) and settings with the "
                f"{len(machines)} machine(s) and settings from this file?",
            )
            != QMessageBox.StandardButton.Yes
        ):
            return False
        try:
            if self.store is not None:
                self.store.save_machines(machines)
            if self.settings_store is not None:
                self.settings_store.save(settings)
        except (ConfigError, OSError) as exc:
            QMessageBox.critical(self, "Could not save", str(exc))
            return False
        self._apply_settings(settings)
        self.overview.set_layout(settings.card_order, settings.hidden_cards)
        self._apply_machines(machines)
        for view in self.views.values():
            view.commands.set_saved(settings.saved_commands)
        if self.service is not None:
            self.service.set_machines(machines)
        return True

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
        state = self.states.get(machine_id)
        if state is not None:
            state.snapshot = snapshot
            self._refresh(machine_id)
            alerts = self.alerts.on_snapshot(machine_id, state.machine.name, snapshot, time.time())
            self._handle_alerts(machine_id, alerts)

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
        alerts = self.alerts.on_status(machine_id, state.machine.name, status, time.time())
        self._handle_alerts(machine_id, alerts)

    def _on_processes(self, machine_id: str, procs) -> None:
        view = self.views.get(machine_id)
        if view is not None:
            view.set_processes(procs)

    def _request_processes(self, machine_id: str) -> None:
        if self.service is not None:
            self.service.request_processes(machine_id)

    def closeEvent(self, event) -> None:  # noqa: N802
        tray = self.tray
        if (
            not self._quitting and self.settings.close_to_tray
            and tray is not None and tray.available
        ):  # fmt: skip
            # Keep monitoring in the background; Quit from the tray menu or Machines menu.
            event.ignore()
            self.hide()
            if not self._told_about_tray:
                self._told_about_tray = True
                tray.notify(
                    "ssh-panel is still running",
                    "Monitoring continues in the tray. Use Quit to exit.",
                    warning=False,
                )
            return
        self.terminals.close_all()
        for view in self.views.values():
            view.commands.close_all()
        if self.service is not None:
            self.service.stop()
        if self.history is not None:
            self.history.stop()
        if tray is not None:
            tray.hide()
        super().closeEvent(event)
        if tray is not None:
            QApplication.instance().quit()  # quit-on-last-window-closed is off with a tray


def retention_from(settings: AppSettings) -> Retention:
    return Retention(
        settings.history_raw_hours, settings.history_minute_days, settings.history_quarter_days
    )
