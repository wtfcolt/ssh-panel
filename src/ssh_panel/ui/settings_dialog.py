"""Settings: polling interval, history retention, external terminal (HIST-03, TERM-04)."""

from __future__ import annotations

import copy
import dataclasses

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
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
        self.ssh_keepalive = QCheckBox("Keep SSH terminal sessions active")
        self.ssh_keepalive.setChecked(settings.ssh_keepalive)
        self.ssh_keepalive.setToolTip(
            "Send SSH keepalives and disable client-side idle expiry for new connections. "
            "The server or remote shell can still end a session."
        )
        form = QFormLayout()
        form.addRow("Poll every", self.interval)
        form.addRow("Keep every sample for", self.raw)
        form.addRow("Keep 1-minute averages for", self.minute)
        form.addRow("Keep 15-minute averages for", self.quarter)
        form.addRow("External terminal command", self.terminal)
        form.addRow("SSH terminals", self.ssh_keepalive)
        self.close_to_tray = QCheckBox("Closing the window keeps monitoring in the system tray")
        self.close_to_tray.setChecked(settings.close_to_tray)
        form.addRow("Window", self.close_to_tray)

        # Alerts (ALRT-01/02)
        self.alerts_enabled = QCheckBox(
            "Enable alerts (desktop notifications and warnings on the cards)"
        )
        self.alerts_enabled.setChecked(settings.alerts_enabled)
        self.cpu_pct = spin(settings.alert_cpu_pct, 1, 100, " %")
        self.cpu_minutes = spin(settings.alert_cpu_minutes, 0, 120, " min")
        self.mem_pct = spin(settings.alert_mem_pct, 1, 100, " %")
        self.disk_pct = spin(settings.alert_disk_pct, 1, 100, " %")
        self.offline = QCheckBox("Alert when a machine goes offline and when it is back")
        self.offline.setChecked(settings.alert_offline)
        self.grace = spin(settings.alert_offline_grace_s, 0, 3600, " s")
        alerts = QGroupBox("Alerts")
        af = QFormLayout(alerts)
        af.addRow(self.alerts_enabled)
        cpu_row = QHBoxLayout()
        cpu_row.addWidget(self.cpu_pct)
        cpu_row.addWidget(QLabel("for at least"))
        cpu_row.addWidget(self.cpu_minutes)
        af.addRow("CPU above", cpu_row)
        af.addRow("Memory above", self.mem_pct)
        af.addRow("Any disk above", self.disk_pct)
        af.addRow(self.offline)
        af.addRow("Ignore drops shorter than", self.grace)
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
        layout.addWidget(alerts)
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
            ssh_keepalive=self.ssh_keepalive.isChecked(),
            close_to_tray=self.close_to_tray.isChecked(),
            alerts_enabled=self.alerts_enabled.isChecked(),
            alert_cpu_pct=self.cpu_pct.value(),
            alert_cpu_minutes=self.cpu_minutes.value(),
            alert_mem_pct=self.mem_pct.value(),
            alert_disk_pct=self.disk_pct.value(),
            alert_offline=self.offline.isChecked(),
            alert_offline_grace_s=self.grace.value(),
        )
        try:
            s.validate()
        except ConfigError as exc:
            self.error.setText(str(exc))
            return
        self.settings = s
        self.accept()
