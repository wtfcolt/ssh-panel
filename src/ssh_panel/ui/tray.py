"""System tray icon and desktop notifications (ALRT-02, ALRT-07, TD-021).

Notifications go through the tray icon (Qt sends them to the desktop's notification
service). Without a tray, ``notify-send`` is used if installed; otherwise alerts are
only shown in the window.
"""

from __future__ import annotations

import logging
import shutil
import subprocess

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ssh_panel.ui.theme import COLORS

log = logging.getLogger(__name__)


def app_icon(status_color: str | None = None) -> QIcon:
    """A small monitor with a status dot, drawn in code (no image files to ship)."""
    icon = QIcon()
    for size in (16, 22, 32, 48, 64, 128):
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        u = size / 16.0
        p.setPen(QPen(QColor(COLORS["text"]), max(1.0, 1.2 * u)))
        p.setBrush(QColor(COLORS["base"]))
        p.drawRoundedRect(QRectF(1 * u, 2 * u, 14 * u, 10 * u), 2 * u, 2 * u)
        p.setPen(QPen(QColor("#5ea2ff"), 1.2 * u))
        for i, h in enumerate((3, 5, 2, 6)):  # bars of a little chart
            x = (3.5 + 2.2 * i) * u
            p.drawLine(x, 10 * u, x, (10 - h) * u)
        p.setPen(QPen(QColor(COLORS["text"]), max(1.0, 1.2 * u)))
        p.drawLine(5 * u, 14.5 * u, 11 * u, 14.5 * u)
        if status_color:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(status_color))
            p.drawEllipse(QRectF(10 * u, 9.5 * u, 6 * u, 6 * u))
        p.end()
        icon.addPixmap(pm)
    return icon


class Tray(QObject):
    show_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self.icon: QSystemTrayIcon | None = None
        self._state = None
        if self.available:
            self.icon = QSystemTrayIcon(app_icon(COLORS["ok"]), self)
            menu = QMenu()
            show = QAction("Show ssh-panel", menu)
            show.triggered.connect(self.show_requested)
            quit_action = QAction("Quit", menu)
            quit_action.triggered.connect(self.quit_requested)
            menu.addAction(show)
            menu.addSeparator()
            menu.addAction(quit_action)
            self._menu = menu
            self.icon.setContextMenu(menu)
            self.icon.activated.connect(self._activated)
            self.icon.setToolTip("ssh-panel")
            self.icon.show()

    def _activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_requested.emit()

    def set_state(self, problems: int, tooltip: str) -> None:
        """Green when all is well, red when any alert or offline machine is active."""
        if self.icon is None:
            return
        state = problems > 0
        if state != self._state:
            self._state = state
            self.icon.setIcon(app_icon(COLORS["error"] if state else COLORS["ok"]))
        self.icon.setToolTip(tooltip)

    def notify(self, title: str, body: str, warning: bool = True) -> None:
        if self.icon is not None and QSystemTrayIcon.supportsMessages():
            kind = (
                QSystemTrayIcon.MessageIcon.Warning
                if warning
                else QSystemTrayIcon.MessageIcon.Information
            )
            self.icon.showMessage(title, body, kind, 10_000)
            return
        tool = shutil.which("notify-send")
        if tool:
            try:  # "normal" urgency: critical ones never time out on some desktops
                subprocess.Popen(
                    [tool, "-a", "ssh-panel", "-u", "normal", "--", title, body],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )  # fmt: skip
            except OSError as exc:
                log.warning("notify-send failed: %s", exc)
            return
        log.info("Alert (no notification service): %s: %s", title, body)

    def hide(self) -> None:
        if self.icon is not None:
            self.icon.hide()
