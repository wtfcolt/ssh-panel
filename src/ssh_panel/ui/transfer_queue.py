"""The per-machine SFTP transfer queue."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.management.files import Transfer


class TransferQueue(QWidget):
    settled = Signal()  # no work can run until another job is added or the queue resumes
    uploaded = Signal()

    def __init__(self, machine_id: str, monitor, parent=None) -> None:
        super().__init__(parent)
        self.machine_id = machine_id
        self.monitor = monitor
        self._pending: deque[tuple[QTreeWidgetItem, Callable]] = deque()
        self._active: tuple[int, QTreeWidgetItem] | None = None
        self._finished: list[QTreeWidgetItem] = []
        self._online = False
        self._paused = False
        monitor.sftp_done.connect(self._on_done)

        self.tree = QTreeWidget()
        self.tree.setAccessibleName("Transfer queue")
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels(["File", "From", "To", "Status"])
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tree.itemSelectionChanged.connect(self._update_controls)
        self.pause_button = QPushButton()
        self.pause_button.clicked.connect(self._toggle_pause)
        self.remove_button = QPushButton("Remove queued")
        self.remove_button.clicked.connect(self._remove_selected)
        self.clear_button = QPushButton("Clear finished")
        self.clear_button.clicked.connect(self._clear_finished)
        self.summary = QLabel()
        actions = QHBoxLayout()
        actions.addWidget(QLabel("Transfer queue"))
        actions.addWidget(self.summary)
        actions.addStretch()
        actions.addWidget(self.pause_button)
        actions.addWidget(self.remove_button)
        actions.addWidget(self.clear_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(actions)
        layout.addWidget(self.tree)
        self._update_controls()

    @property
    def busy(self) -> bool:
        return self._active is not None or bool(self._pending)

    def set_online(self, online: bool) -> None:
        self._online = online
        self._advance()

    def add(self, name: str, source: str, destination: str, operation: Callable) -> None:
        item = QTreeWidgetItem([name, source, destination, "Queued"])
        for column, text in enumerate((name, source, destination)):
            item.setToolTip(column, text)
        self.tree.addTopLevelItem(item)
        self._pending.append((item, operation))
        self._advance()

    def _advance(self) -> None:
        if self._active is None:
            if self._pending and self._online and not self._paused:
                item, operation = self._pending.popleft()
                item.setText(3, "Transferring…")
                request = self.monitor.run_sftp(self.machine_id, operation)
                self._active = (request, item)
            else:
                self.settled.emit()
        self._update_controls()

    def _on_done(self, request: int, machine_id: str, result) -> None:
        if machine_id != self.machine_id or self._active is None or request != self._active[0]:
            return
        _, item = self._active
        self._active = None
        self._finished.append(item)
        if isinstance(result, Transfer):
            item.setText(3, "Completed")
            if result.uploaded:
                self.uploaded.emit()
        else:
            item.setText(3, f"Failed · {result}")
            item.setToolTip(3, str(result))
        self._advance()

    def _toggle_pause(self) -> None:
        self._paused = not self._paused
        self._advance()

    def _remove_selected(self) -> None:
        selected = self.tree.selectedItems()
        removing = [item for item, _ in self._pending if item in selected]
        self._pending = deque((item, op) for item, op in self._pending if item not in removing)
        for item in removing:
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
        self._advance()

    def _clear_finished(self) -> None:
        finished, self._finished = self._finished, []
        for item in finished:
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
        self._update_controls()

    def _update_controls(self) -> None:
        summary = f"{len(self._pending)} queued"
        if self._active is not None:
            summary += " · 1 active"
        if self._paused:
            summary += " · Paused"
        elif self._pending and not self._online:
            summary += " · Waiting for SSH"
        self.summary.setText(summary)
        self.pause_button.setText("Resume" if self._paused else "Pause")
        self.pause_button.setToolTip("Let the active transfer finish and hold queued files")
        selected = self.tree.selectedItems()
        self.remove_button.setEnabled(any(item in selected for item, _ in self._pending))
        self.clear_button.setEnabled(bool(self._finished))
