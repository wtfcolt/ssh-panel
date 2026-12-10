"""Machine-tab sections for management actions (PHASE-05): services, logs, commands.

Every action is explicit, destructive ones are confirmed, and nothing is elevated:
when the SSH user lacks permission, the user may choose to run the same command with
sudo in an embedded terminal, where they type the password into sudo (TD-020).
"""

from __future__ import annotations

import time

from PySide6.QtCore import QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QColor, QFont, QStandardItem, QStandardItemModel, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.management import commands as c
from ssh_panel.ui.theme import COLORS


def confirm(parent, title: str, text: str, ok: str) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton(ok, QMessageBox.ButtonRole.AcceptRole)
    box.addButton(QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    box.exec()
    return box.clickedButton() is yes


def offer_sudo(parent, machine_name: str, problem: str, argv: list[str]) -> bool:
    """Ask whether to run ``sudo argv`` in a terminal. Returns True if the user agrees."""
    cmd = " ".join(c.sudo_argv(argv))
    return confirm(
        parent,
        "Permission needed",
        f"{problem}\n\nRun it with sudo in a terminal on {machine_name}?\n\n    {cmd}\n\n"
        "You type your sudo password into sudo in that terminal. ssh-panel never sees it.",
        "Open terminal with sudo",
    )


def _muted(label: QLabel) -> QLabel:
    label.setStyleSheet(f"color: {COLORS['muted']};")
    label.setWordWrap(True)
    return label


def _table_view(model) -> QTableView:
    view = QTableView()
    view.setModel(model)
    view.setSortingEnabled(True)
    view.verticalHeader().setVisible(False)
    view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
    view.setAlternatingRowColors(True)
    view.horizontalHeader().setStretchLastSection(True)
    view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
    return view


def _mono() -> QFont:
    font = QFont("Monospace")
    font.setStyleHint(QFont.StyleHint.TypeWriter)
    return font


class _Section(QWidget):
    """Base: knows its machine and the requests it sent to the ManagementService."""

    # machine id, script, tab title: open a one-off terminal session (sudo actions)
    terminal_requested = Signal(str, str, str)

    def __init__(self, machine_id: str, machine_name: str, management, parent=None) -> None:
        super().__init__(parent)
        self.machine_id = machine_id
        self.machine_name = machine_name
        self.management = management
        self._requests: dict[int, object] = {}
        if management is not None:
            management.finished.connect(self._on_finished)

    def _track(self, request_id: int, context=None) -> None:
        self._requests[request_id] = context

    def _on_finished(self, request_id: int, machine_id: str, payload) -> None:
        if request_id in self._requests:
            self.handle_result(self._requests.pop(request_id), payload)

    def handle_result(self, context, payload) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def open_sudo_terminal(self, argv: list[str], title: str) -> None:
        self.terminal_requested.emit(self.machine_id, c.terminal_script(c.sudo_argv(argv)), title)


# ---- services (MGMT-02) -----------------------------------------------------------------


class ServicesView(_Section):
    logs_requested = Signal(str)  # unit
    COLUMNS = ["Service", "Active", "State", "Enabled", "Description"]
    FILTERS = (("All services", None), ("Running", "running"), ("Failed", "failed"))

    def __init__(self, machine_id, machine_name, management, parent=None) -> None:
        super().__init__(machine_id, machine_name, management, parent)
        self.services: list[c.ServiceInfo] = []
        self.loaded = False
        self.model = QStandardItemModel(0, len(self.COLUMNS))
        self.model.setHorizontalHeaderLabels(self.COLUMNS)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.view = _table_view(self.proxy)
        self.view.selectionModel().selectionChanged.connect(lambda *_: self._update_buttons())
        self.view.doubleClicked.connect(lambda _i: self._show_logs())
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter services")
        self.filter.textChanged.connect(self.proxy.setFilterFixedString)
        self.state_filter = QComboBox()
        for label, _ in self.FILTERS:
            self.state_filter.addItem(label)
        self.state_filter.currentIndexChanged.connect(lambda _i: self._fill())
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        self.buttons = {}
        actions = QHBoxLayout()
        for action in c.SERVICE_ACTIONS:
            b = QPushButton(action.capitalize())
            b.clicked.connect(lambda _c=False, a=action: self._act(a))
            self.buttons[action] = b
            actions.addWidget(b)
        self.logs_button = QPushButton("Show logs")
        self.logs_button.clicked.connect(self._show_logs)
        actions.addWidget(self.logs_button)
        actions.addStretch(1)
        self.info = _muted(QLabel("Open this tab to load services."))
        top = QHBoxLayout()
        top.addWidget(self.filter, 1)
        top.addWidget(self.state_filter)
        top.addWidget(refresh)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.view, 1)
        layout.addLayout(actions)
        layout.addWidget(self.info)
        self._update_buttons()

    def refresh(self) -> None:
        if self.management is None:
            return
        self.info.setText("Loading services…")
        self._track(self.management.list_services(self.machine_id), "list")

    def selected(self) -> c.ServiceInfo | None:
        rows = self.view.selectionModel().selectedRows()
        if not rows:
            return None
        unit = self.proxy.mapToSource(rows[0]).siblingAtColumn(0).data(Qt.ItemDataRole.UserRole)
        return next((s for s in self.services if s.unit == unit), None)

    def _update_buttons(self) -> None:
        svc = self.selected()
        for b in self.buttons.values():
            b.setEnabled(svc is not None and self.management is not None)
        if svc is not None:
            running = svc.active in ("active", "activating", "reloading")
            self.buttons["start"].setEnabled(not running)
            self.buttons["stop"].setEnabled(running)
        self.logs_button.setEnabled(svc is not None)

    def _fill(self) -> None:
        keep = self.selected()
        wanted = self.FILTERS[self.state_filter.currentIndex()][1]
        self.model.setRowCount(0)
        colors = {"active": COLORS["ok"], "failed": COLORS["error"]}
        for svc in self.services:
            if wanted == "running" and svc.sub != "running":
                continue
            if wanted == "failed" and svc.active != "failed":
                continue
            row = [QStandardItem(t) for t in (
                svc.name, svc.active, svc.sub, svc.file_state or "–", svc.description,
            )]  # fmt: skip
            row[0].setData(svc.unit, Qt.ItemDataRole.UserRole)
            if svc.active in colors:
                row[1].setForeground(QColor(colors[svc.active]))
            self.model.appendRow(row)
        running = sum(1 for s in self.services if s.sub == "running")
        failed = sum(1 for s in self.services if s.active == "failed")
        self.info.setText(
            f"{len(self.services)} services · {running} running · {failed} failed. "
            "Actions run as your SSH user; if that is not allowed you can use sudo in a terminal."
        )
        if keep is not None:
            self.select_unit(keep.unit)
        self._update_buttons()

    def select_unit(self, unit: str) -> None:
        for r in range(self.proxy.rowCount()):
            idx = self.proxy.index(r, 0)
            if idx.data(Qt.ItemDataRole.UserRole) == unit:
                self.view.selectRow(r)
                return

    def _act(self, action: str) -> None:
        svc = self.selected()
        if svc is None or self.management is None:
            return
        if not confirm(
            self,
            f"{action.capitalize()} service",
            f"{action.capitalize()} {svc.unit} on {self.machine_name}?",
            action.capitalize(),
        ):
            return
        self.info.setText(f"{action.capitalize()}ing {svc.unit}…")
        self._track(
            self.management.service_action(self.machine_id, svc.unit, action), (action, svc.unit)
        )

    def _show_logs(self) -> None:
        svc = self.selected()
        if svc is not None:
            self.logs_requested.emit(svc.unit)

    def handle_result(self, context, payload) -> None:
        if context == "list":
            if isinstance(payload, str):
                self.info.setText(payload)
                return
            self.services = payload
            self.loaded = True
            self._fill()
            return
        action, unit = context
        if isinstance(payload, str):
            self.info.setText(payload)
            QMessageBox.warning(self, "Service", payload)
            return
        self.info.setText(payload.message)
        if payload.needs_root:
            if offer_sudo(self, self.machine_name, payload.message, c.service_argv(unit, action)):
                self.open_sudo_terminal(c.service_argv(unit, action), f"sudo {action} {unit}")
        elif not payload.ok:
            QMessageBox.warning(self, "Service", payload.message)
        self.refresh()


# ---- logs (MGMT-03) ---------------------------------------------------------------------


class LogsView(_Section):
    COLUMNS = ["Time", "Level", "Source", "Message"]
    LEVELS = (
        ("All levels", None),
        ("Info and above", 6),
        ("Warnings and above", 4),
        ("Errors and above", 3),
    )
    LINES = (100, 300, 1000, 3000)

    def __init__(self, machine_id, machine_name, management, parent=None) -> None:
        super().__init__(machine_id, machine_name, management, parent)
        self.loaded = False
        self.entries: list[c.LogEntry] = []
        self.unit = QLineEdit()
        self.unit.setPlaceholderText("All services, or a service such as ssh.service")
        self.unit.returnPressed.connect(self.refresh)
        self.level = QComboBox()
        for label, _ in self.LEVELS:
            self.level.addItem(label)
        self.lines = QComboBox()
        for n in self.LINES:
            self.lines.addItem(f"Last {n}", n)
        self.lines.setCurrentIndex(1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search shown entries")
        self.model = QStandardItemModel(0, len(self.COLUMNS))
        self.model.setHorizontalHeaderLabels(self.COLUMNS)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)
        self.view = _table_view(self.proxy)
        self.view.setSortingEnabled(False)
        self.view.setWordWrap(False)
        self.info = _muted(QLabel("Open this tab to load recent logs."))
        top = QHBoxLayout()
        top.addWidget(self.unit, 2)
        top.addWidget(self.level)
        top.addWidget(self.lines)
        top.addWidget(refresh)
        top.addWidget(self.search, 1)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.info)

    def show_unit(self, unit: str) -> None:
        self.unit.setText(unit)
        self.refresh()

    def _unit(self) -> str | None:
        text = self.unit.text().strip()
        if not text:
            return None
        return text if "." in text else text + ".service"

    def refresh(self) -> None:
        if self.management is None:
            return
        unit = self._unit()
        if unit is not None and not c.valid_unit(unit):
            self.info.setText(f"{unit!r} is not a service name.")
            return
        self.info.setText("Loading logs…")
        self._track(
            self.management.journal(
                self.machine_id,
                unit,
                self.LEVELS[self.level.currentIndex()][1],
                self.lines.currentData(),
            )
        )

    def handle_result(self, _context, payload) -> None:
        if isinstance(payload, str):
            self.info.setText(payload)
            return
        entries, note = payload
        self.entries = entries
        self.loaded = True
        self.model.setRowCount(0)
        colors = {0: "error", 1: "error", 2: "error", 3: "error", 4: "warn"}
        for e in reversed(entries):  # newest first
            when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(e.timestamp))
            level = c.PRIORITY_NAMES[e.priority] if 0 <= e.priority < 8 else str(e.priority)
            source = e.source + (f"[{e.pid}]" if e.pid else "")
            row = [QStandardItem(t) for t in (when, level, source, e.message)]
            row[3].setToolTip(e.message[:2000])
            if e.priority in colors:
                for item in row[1:2]:
                    item.setForeground(QColor(COLORS[colors[e.priority]]))
            self.model.appendRow(row)
        self.view.resizeColumnsToContents()
        text = f"{len(entries)} entries, newest first."
        self.info.setText(f"{text} {note}" if note else text)


# ---- custom commands (MGMT-04) ----------------------------------------------------------


class CommandsView(_Section):
    saved_changed = Signal(list)  # new saved-commands list for the settings

    def __init__(self, machine_id, machine_name, management, parent=None) -> None:
        super().__init__(machine_id, machine_name, management, parent)
        if management is not None:
            management.output.connect(self._on_output)
        self.saved: list[dict] = []
        self.saved_list = QListWidget()
        self.saved_list.itemClicked.connect(self._load_saved)
        self.saved_list.itemDoubleClicked.connect(lambda _i: self.run())
        save = QPushButton("Save…")
        save.clicked.connect(self._save)
        delete = QPushButton("Delete")
        delete.clicked.connect(self._delete)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel("Saved commands (shared by all machines)"))
        lv.addWidget(self.saved_list, 1)
        lb = QHBoxLayout()
        lb.addWidget(save)
        lb.addWidget(delete)
        lv.addLayout(lb)

        self.command = QPlainTextEdit()
        self.command.setFont(_mono())
        self.command.setPlaceholderText("Command to run, for example: df -h; free -m")
        self.command.setMaximumHeight(90)
        self.run_button = QPushButton("Run")
        self.run_button.clicked.connect(self.run)
        self.run_button.setEnabled(management is not None)
        in_terminal = QPushButton("Run in terminal")
        in_terminal.setToolTip("For interactive commands or sudo: runs in an embedded terminal")
        in_terminal.clicked.connect(self.run_in_terminal)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(_mono())
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.info = _muted(QLabel(
            "Runs once as your SSH user, without a terminal. For sudo or interactive "
            "commands use Run in terminal."
        ))  # fmt: skip
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.addWidget(self.command)
        rb = QHBoxLayout()
        rb.addWidget(self.run_button)
        rb.addWidget(in_terminal)
        rb.addStretch(1)
        rv.addLayout(rb)
        rv.addWidget(self.output, 1)
        rv.addWidget(self.info)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(1, 3)
        layout = QVBoxLayout(self)
        layout.addWidget(split)

    def set_saved(self, saved: list[dict]) -> None:
        self.saved = [dict(s) for s in saved]
        self.saved_list.clear()
        for s in self.saved:
            item = QListWidgetItem(s["name"])
            item.setToolTip(s["command"])
            self.saved_list.addItem(item)

    def _load_saved(self, item: QListWidgetItem) -> None:
        row = self.saved_list.row(item)
        if 0 <= row < len(self.saved):
            self.command.setPlainText(self.saved[row]["command"])

    def _save(self) -> None:
        cmd = self.command.toPlainText().strip()
        if not cmd:
            return
        name, ok = QInputDialog.getText(self, "Save command", "Name:")
        if ok and name.strip():
            saved = [s for s in self.saved if s["name"] != name.strip()]
            saved.append({"name": name.strip(), "command": cmd})
            self.saved_changed.emit(saved)

    def _delete(self) -> None:
        row = self.saved_list.currentRow()
        if 0 <= row < len(self.saved):
            self.saved_changed.emit(self.saved[:row] + self.saved[row + 1 :])

    def run(self) -> None:
        cmd = self.command.toPlainText().strip()
        if not cmd or not self.run_button.isEnabled():
            return
        if not confirm(
            self,
            "Run command",
            f"Run this on {self.machine_name} as your SSH user?\n\n{cmd[:1000]}",
            "Run",
        ):
            return
        self.output.setPlainText(f"$ {cmd}\n")
        self.info.setText("Running…")
        self.run_button.setEnabled(False)
        self._track(self.management.run_custom(self.machine_id, cmd, stream=True), cmd)

    def _on_output(self, request_id: int, machine_id: str, text: str) -> None:
        if machine_id != self.machine_id or request_id not in self._requests:
            return
        scroll = self.output.verticalScrollBar()
        follow = scroll.value() == scroll.maximum()
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        if follow:
            scroll.setValue(scroll.maximum())

    def run_in_terminal(self) -> None:
        cmd = self.command.toPlainText().strip()
        if cmd:
            self.terminal_requested.emit(self.machine_id, c.terminal_script(cmd), "command")

    def handle_result(self, cmd, payload) -> None:
        self.run_button.setEnabled(True)
        if isinstance(payload, str):
            self.info.setText(payload)
            return
        status = f"Finished with exit status {payload.exit_status}."
        if "sudo" in cmd:
            output = self.output.toPlainText()[len(cmd) + 3 :]
            if "terminal is required" in output or "password is required" in output:
                status += " sudo needs a terminal for the password: use Run in terminal."
        self.info.setText(status)
