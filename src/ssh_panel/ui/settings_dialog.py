"""Settings: polling interval, history retention, external terminal (HIST-03, TERM-04)."""

from __future__ import annotations

import copy
import dataclasses

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from ssh_panel.config.models import ConfigError
from ssh_panel.config.settings import AppSettings
from ssh_panel.ui.theme import COLORS


class SettingsDialog(QDialog):
    def __init__(self, settings: AppSettings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.settings = copy.copy(settings)

        def spin(value, lo, hi, suffix, decimals=0):
            box = QDoubleSpinBox()
            box.setRange(lo, hi)
            box.setDecimals(decimals)
            box.setSuffix(suffix)
            box.setValue(value)
            return box

        self.interval = spin(settings.poll_interval_s, 1, 300, " s", 1)
        self.raw = spin(settings.history_raw_hours, 1, 168, " hours")
        self.minute = spin(settings.history_minute_days, 1, 365, " days")
        self.quarter = spin(settings.history_quarter_days, 1, 3650, " days")
        self.terminal = QLineEdit(settings.external_terminal)
        self.terminal.setPlaceholderText("Automatic (x-terminal-emulator, gnome-terminal, …)")
        form = QFormLayout()
        form.addRow("Poll every", self.interval)
        form.addRow("Keep every sample for", self.raw)
        form.addRow("Keep 1-minute averages for", self.minute)
        form.addRow("Keep 15-minute averages for", self.quarter)
        form.addRow("External terminal command", self.terminal)
        hint = QLabel(
            "A shorter poll interval gives finer graphs but adds load on the machines. "
            "Example terminal command: <code>konsole -e</code>"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLORS['muted']};")
        self.error = QLabel()
        self.error.setStyleSheet(f"color: {COLORS['error']};")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(self.error)
        layout.addWidget(buttons)

    def _save(self) -> None:
        # replace() keeps settings this dialog does not show (saved commands, layout).
        s = dataclasses.replace(
            self.settings,
            poll_interval_s=self.interval.value(),
            history_raw_hours=self.raw.value(),
            history_minute_days=self.minute.value(),
            history_quarter_days=self.quarter.value(),
            external_terminal=self.terminal.text().strip(),
        )
        try:
            s.validate()
        except ConfigError as exc:
            self.error.setText(str(exc))
            return
        self.settings = s
        self.accept()
