"""Connection check dialog (ALRT-04): shows each diagnostic step as it finishes."""

from __future__ import annotations

import asyncio
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from ssh_panel.connections.diagnostics import FAIL, OK, SKIP, WARN, Step, diagnose, report_text
from ssh_panel.ui.theme import COLORS

ICONS = {OK: ("✓", COLORS["ok"]), WARN: ("!", COLORS["warn"]), FAIL: ("✗", COLORS["error"]),
         SKIP: ("–", COLORS["muted"])}  # fmt: skip


class _Bridge(QObject):
    step = Signal(object)
    done = Signal()


class DiagnosticsDialog(QDialog):
    def __init__(self, machine, host_keys, ssh_config=None, parent=None) -> None:
        super().__init__(parent)
        self.machine = machine
        self.steps: list[Step] = []
        self.setWindowTitle(f"Connection check: {machine.name}")
        self.resize(720, 360)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["", "Step", "Result", "Time"])
        self.tree.setRootIsDecorated(False)
        self.tree.setWordWrap(True)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(2, self.tree.header().ResizeMode.Stretch)
        self.tree.setColumnWidth(0, 28)
        self.tree.setColumnWidth(1, 160)
        self.tree.setColumnWidth(2, 400)
        self.status = QLabel("Checking…")
        self.status.setStyleSheet(f"color: {COLORS['muted']};")
        copy = QPushButton("Copy report")
        copy.clicked.connect(
            lambda: QGuiApplication.clipboard().setText(report_text(machine, self.steps))
        )
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.addButton(copy, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "Read-only check. It uses its own short connection and never accepts host keys."
        ))  # fmt: skip
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.status)
        layout.addWidget(buttons)
        self.bridge = _Bridge()
        self.bridge.step.connect(self._add)
        self.bridge.done.connect(self._finished)
        self.finished_running = False

        def work():
            try:
                asyncio.run(diagnose(machine, host_keys, self.bridge.step.emit,
                                     ssh_config=ssh_config))  # fmt: skip
            except Exception as exc:  # noqa: BLE001 - shown, never fatal
                self.bridge.step.emit(Step("Check", FAIL, f"Internal error: {exc}"))
            self.bridge.done.emit()

        self.thread = threading.Thread(target=work, name="ssh-panel-diagnose", daemon=True)
        self.thread.start()

    def _add(self, step: Step) -> None:
        self.steps.append(step)
        mark, color = ICONS.get(step.status, ("?", COLORS["muted"]))
        ms = f"{step.ms:.0f} ms" if step.ms is not None else ""
        item = QTreeWidgetItem([mark, step.name, step.detail, ms])
        item.setForeground(0, QColor(color))
        item.setToolTip(2, step.detail)
        item.setTextAlignment(3, Qt.AlignmentFlag.AlignRight)
        self.tree.addTopLevelItem(item)

    def _finished(self) -> None:
        self.finished_running = True
        worst = {s.status for s in self.steps}
        if FAIL in worst:
            self.status.setText("Problem found: see the failed step.")
        elif WARN in worst:
            self.status.setText("Works, with warnings.")
        else:
            self.status.setText("Everything works.")
