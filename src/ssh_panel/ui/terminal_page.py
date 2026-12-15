"""Terminals tab: several labelled sessions in tabs, optional side-by-side split
(TERM-02, FR-TERM-03/04/05)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.config.models import Machine
from ssh_panel.terminal.external import NoTerminalFound, open_external
from ssh_panel.terminal.widget import TerminalSession
from ssh_panel.ui.theme import COLORS


class TerminalPage(QWidget):
    sessions_changed = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.machines: list[Machine] = []
        self.external_command = ""  # user setting; empty means auto-detect
        self.ssh_keepalive = False
        self.picker = QComboBox()
        self.picker.setMinimumWidth(220)
        new = QPushButton("New terminal")
        new.clicked.connect(lambda: self.open_session(self._picked()))
        split = QPushButton("Split")
        split.setToolTip("Open a second session beside the current one")
        split.clicked.connect(self.split_current)
        external = QPushButton("Open in external terminal")
        external.clicked.connect(lambda: self.open_external(self._picked()))
        hint = QLabel("Copy: Ctrl+Shift+C · Paste: Ctrl+Shift+V")
        hint.setStyleSheet(f"color: {COLORS['muted']};")
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Machine"))
        bar.addWidget(self.picker)
        bar.addWidget(new)
        bar.addWidget(split)
        bar.addWidget(external)
        bar.addStretch(1)
        bar.addWidget(hint)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.empty = QLabel("No terminals open. Pick a machine and press New terminal.")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.empty, 1)
        self._update_empty()

    def set_machines(self, machines: list[Machine]) -> None:
        self.machines = list(machines)
        current = self.picker.currentData()
        self.picker.clear()
        for m in machines:
            self.picker.addItem(m.name, m.id)
        index = self.picker.findData(current)
        self.picker.setCurrentIndex(max(0, index))

    def _picked(self) -> Machine | None:
        machine_id = self.picker.currentData()
        return next((m for m in self.machines if m.id == machine_id), None)

    def _update_empty(self) -> None:
        has = self.tabs.count() > 0
        self.tabs.setVisible(has)
        self.empty.setVisible(not has)
        self.sessions_changed.emit(self.tabs.count())

    def sessions(self) -> list[TerminalSession]:
        found = []
        for i in range(self.tabs.count()):
            found += self.tabs.widget(i).findChildren(TerminalSession)
        return found

    def open_session(
        self, machine: Machine | None, script: str | None = None, title: str = ""
    ) -> TerminalSession | None:
        if machine is None:
            return None
        session = TerminalSession(
            machine, script=script, title=title, ssh_keepalive=self.ssh_keepalive
        )
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(session)
        index = self.tabs.addTab(splitter, session.label)
        self.tabs.setTabToolTip(index, f"{machine.name}: {machine.host or 'this computer'}")
        self.tabs.setCurrentIndex(index)
        self._update_empty()
        return session

    def split_current(self) -> TerminalSession | None:
        splitter = self.tabs.currentWidget()
        machine = self._picked()
        if not isinstance(splitter, QSplitter) or machine is None:
            return self.open_session(machine)
        session = TerminalSession(machine, ssh_keepalive=self.ssh_keepalive)
        splitter.addWidget(session)
        labels = [splitter.widget(i).label for i in range(splitter.count())]
        self.tabs.setTabText(self.tabs.currentIndex(), " | ".join(labels))
        return session

    def close_tab(self, index: int) -> None:
        widget = self.tabs.widget(index)
        for session in widget.findChildren(TerminalSession):
            session.close_session()
        self.tabs.removeTab(index)
        widget.deleteLater()
        self._update_empty()

    def open_external(self, machine: Machine | None) -> None:
        if machine is None:
            return
        try:
            open_external(machine, self.external_command, ssh_keepalive=self.ssh_keepalive)
        except NoTerminalFound as exc:
            QMessageBox.warning(self, "External terminal", str(exc))

    def close_all(self) -> None:
        while self.tabs.count():
            self.close_tab(0)
