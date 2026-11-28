"""Main window skeleton (FND-02). The dashboard itself arrives in Phase 2 (MON-03)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ssh_panel import __version__
from ssh_panel.config.models import Machine, MachineKind
from ssh_panel.ui.theme import COLORS


class MainWindow(QMainWindow):
    def __init__(self, machines: list[Machine], config_error: str | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"ssh-panel {__version__}")
        self.resize(1100, 700)

        self.machine_list = QListWidget()
        self.machine_list.setObjectName("machineList")
        for machine in machines:
            label = machine.name
            if machine.kind is MachineKind.SSH:
                label += f"  ({machine.host})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, machine.id)
            self.machine_list.addItem(item)

        placeholder = QWidget()
        layout = QVBoxLayout(placeholder)
        title = QLabel("Overview")
        title.setStyleSheet("font-size: 20px; font-weight: 600;")
        note = QLabel(
            config_error
            or "Monitoring is not implemented yet. The live dashboard arrives in Phase 2."
        )
        note.setWordWrap(True)
        note.setObjectName("statusNote")
        color = COLORS["error"] if config_error else COLORS["muted"]
        note.setStyleSheet(f"color: {color};")
        layout.addWidget(title)
        layout.addWidget(note)
        layout.addStretch(1)

        splitter = QSplitter()
        splitter.addWidget(self.machine_list)
        splitter.addWidget(placeholder)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 840])
        self.setCentralWidget(splitter)
        self.statusBar().showMessage(f"{len(machines)} machine(s) configured")
