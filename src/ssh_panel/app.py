"""Application entry point: ``ssh-panel`` or ``python -m ssh_panel``."""

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from ssh_panel.config import AppPaths, ConfigError, ConfigStore
from ssh_panel.config.store import default_machines
from ssh_panel.ui.main_window import MainWindow
from ssh_panel.ui.theme import apply_dark_theme


def build_window(paths: AppPaths | None = None) -> MainWindow:
    paths = paths or AppPaths.default()
    error = None
    try:
        machines = ConfigStore(paths.machines_file).load_machines()
    except ConfigError as exc:
        # Show the problem instead of crashing or overwriting the user's file.
        error = f"Configuration problem: {exc}"
        machines = default_machines()
    return MainWindow(machines, config_error=error)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("ssh-panel")
    app.setDesktopFileName("ssh-panel")
    apply_dark_theme(app)
    window = build_window()
    window.show()
    return app.exec()
