"""Application entry point: ``ssh-panel`` or ``python -m ssh_panel``."""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ssh_panel.config import AppPaths, ConfigError, ConfigStore
from ssh_panel.config.settings import AppSettings, SettingsStore
from ssh_panel.config.store import default_machines
from ssh_panel.connections.hostkeys import HostKeyStore
from ssh_panel.history.store import HistoryStore
from ssh_panel.management.service import ManagementService
from ssh_panel.monitoring.service import MonitorService
from ssh_panel.ui.main_window import MainWindow, retention_from
from ssh_panel.ui.theme import apply_dark_theme
from ssh_panel.ui.tray import Tray


def build_window(
    paths: AppPaths | None = None, start_monitoring: bool = True, tray: bool = False
) -> MainWindow:
    paths = paths or AppPaths.default()
    store = ConfigStore(paths.machines_file)
    settings_store = SettingsStore(paths.settings_file)
    errors = []
    try:
        machines = store.load_machines()
    except ConfigError as exc:
        # Show the problem instead of crashing or overwriting the user's file.
        errors.append(f"Configuration problem: {exc}")
        machines = default_machines()
    try:
        settings = settings_store.load()
    except ConfigError as exc:
        errors.append(f"Settings problem (using defaults): {exc}")
        settings = AppSettings()
    service = MonitorService(HostKeyStore(), interval=settings.poll_interval_s)
    history = HistoryStore(paths.history_file, retention_from(settings))
    # record() is thread-safe and only enqueues, so call it directly on the worker thread.
    service.snapshot.connect(history.record, Qt.ConnectionType.DirectConnection)
    window = MainWindow(
        machines,
        service=service,
        store=store,
        config_error="  ".join(errors) or None,
        history=history,
        settings=settings,
        settings_store=settings_store,
        management=ManagementService(service),
        tray=Tray() if tray else None,
    )
    if start_monitoring:
        history.start()
        history.request_latest()
        service.start(machines)
    return window


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    # asyncssh logs every channel and command at INFO (one line per poll); keep its warnings.
    logging.getLogger("asyncssh").setLevel(logging.WARNING)
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("ssh-panel")
    app.setDesktopFileName("ssh-panel")  # matches ssh-panel.desktop (menu entry, taskbar)
    apply_dark_theme(app)
    window = build_window(tray=True)
    if window.tray is not None and window.tray.available:
        # Closing the window keeps monitoring in the tray (ALRT-07); Quit exits.
        app.setQuitOnLastWindowClosed(False)
    window.show()
    return app.exec()
