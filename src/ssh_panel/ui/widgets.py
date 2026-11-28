"""Small reusable widgets."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QProgressBar

from ssh_panel.monitoring.models import Health, MachineStatus
from ssh_panel.ui.theme import COLORS

HEALTH_TEXT = {
    Health.CONNECTING: ("Connecting…", COLORS["muted"]),
    Health.ONLINE: ("Online", COLORS["ok"]),
    Health.RECONNECTING: ("Reconnecting", COLORS["warn"]),
    Health.NEEDS_ACTION: ("Needs attention", COLORS["error"]),
    Health.STOPPED: ("Stopped", COLORS["muted"]),
}


def usage_color(value: float) -> str:
    if value >= 90:
        return COLORS["error"]
    if value >= 75:
        return COLORS["warn"]
    return COLORS["highlight"]


class UsageBar(QProgressBar):
    """0-100 % bar whose colour turns amber at 75 % and red at 90 %."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setRange(0, 1000)
        self.setTextVisible(True)
        self.setFixedHeight(16)
        self.set_value(None)

    def set_value(self, value: float | None, text: str | None = None) -> None:
        if value is None:
            self.setValue(0)
            self.setFormat(text or "–")
            color = COLORS["muted"]
        else:
            self.setValue(int(max(0.0, min(100.0, value)) * 10))
            self.setFormat(text or f"{value:.0f}%")
            color = usage_color(value)
        self.setStyleSheet(
            f"QProgressBar {{ border: 1px solid {COLORS['button']}; border-radius: 3px;"
            f" background: {COLORS['base']}; text-align: center; font-size: 11px; }}"
            f"QProgressBar::chunk {{ background: {color}; border-radius: 2px; }}"
        )


class StatusBadge(QLabel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.set_status(MachineStatus(Health.CONNECTING))

    def set_status(self, status: MachineStatus) -> None:
        text, color = HEALTH_TEXT[status.health]
        if status.health is Health.RECONNECTING and status.retry_in_s:
            text = f"Reconnecting (retry in {status.retry_in_s:.0f}s)"
        self.setText(f"<span style='color:{color}'>●</span> {text}")
        self.setToolTip(status.message)
