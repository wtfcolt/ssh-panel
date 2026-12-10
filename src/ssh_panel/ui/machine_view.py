"""Detailed view of one machine, shown in its own tab (MON-04, MON-08, MON-09)."""

from __future__ import annotations

from PySide6.QtCore import QSortFilterProxyModel, Qt, QTimer, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.config.models import MachineKind
from ssh_panel.management import commands as mc
from ssh_panel.monitoring.models import Health, ProcessInfo
from ssh_panel.ui import format as fmt
from ssh_panel.ui.dashboard import ACTION_LABELS
from ssh_panel.ui.files_view import FilesView
from ssh_panel.ui.history_view import HistoryView
from ssh_panel.ui.management_view import (
    CommandsView,
    LogsView,
    ServicesView,
    confirm,
    offer_sudo,
)
from ssh_panel.ui.state import MachineState
from ssh_panel.ui.theme import COLORS
from ssh_panel.ui.widgets import StatusBadge, UsageBar

PROCESS_REFRESH_MS = 3000


class _NumItem(QTableWidgetItem):
    """Table item that sorts by a numeric value instead of its text."""

    def __init__(self, text: str, value: float) -> None:
        super().__init__(text)
        self.setData(Qt.ItemDataRole.UserRole, value)
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, other) -> bool:
        return (self.data(Qt.ItemDataRole.UserRole) or 0) < (
            other.data(Qt.ItemDataRole.UserRole) or 0
        )


def _table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.setAlternatingRowColors(True)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    t.horizontalHeader().setStretchLastSection(True)
    return t


class ProcessTable(QWidget):
    """Process list, sortable by CPU and memory (FR-PROC-01/02), with an explicit,
    confirmed End process action (MGMT-01)."""

    end_requested = Signal(int, str)  # pid, name

    COLUMNS = ["PID", "User", "CPU %", "Mem %", "Memory", "Name"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.model = QStandardItemModel(0, len(self.COLUMNS))
        self.model.setHorizontalHeaderLabels(self.COLUMNS)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setSortingEnabled(True)
        self.view.sortByColumn(2, Qt.SortOrder.DescendingOrder)
        self.view.verticalHeader().setVisible(False)
        self.view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.view.setAlternatingRowColors(True)
        self.view.horizontalHeader().setStretchLastSection(True)
        self.view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.view.selectionModel().selectionChanged.connect(lambda *_: self._update_button())
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._context_menu)
        self.end_button = QPushButton("End process…")
        self.end_button.setEnabled(False)
        self.end_button.clicked.connect(self._request_end)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by name, user or PID")
        self.filter.textChanged.connect(self.proxy.setFilterFixedString)
        self.info = QLabel("Open this tab to load processes.")
        self.info.setStyleSheet(f"color: {COLORS['muted']};")
        top = QHBoxLayout()
        top.addWidget(self.filter, 1)
        top.addWidget(self.info)
        top.addWidget(self.end_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.view)

    def selected(self) -> tuple[int, str] | None:
        rows = self.view.selectionModel().selectedRows()
        if not rows:
            return None
        src = self.proxy.mapToSource(rows[0])
        pid = src.siblingAtColumn(0).data(Qt.ItemDataRole.UserRole)
        name = src.siblingAtColumn(5).data(Qt.ItemDataRole.DisplayRole)
        return int(pid), str(name)

    def _update_button(self) -> None:
        sel = self.selected()
        self.end_button.setEnabled(sel is not None and sel[0] > 1)

    def _request_end(self) -> None:
        sel = self.selected()
        if sel is not None and sel[0] > 1:
            self.end_requested.emit(*sel)

    def _context_menu(self, pos) -> None:
        if self.selected() is None:
            return
        menu = QMenu(self)
        menu.addAction("End process…", self._request_end)
        menu.exec(self.view.viewport().mapToGlobal(pos))

    def select_pid(self, pid: int) -> None:
        for r in range(self.proxy.rowCount()):
            if self.proxy.index(r, 0).data(Qt.ItemDataRole.UserRole) == pid:
                self.view.selectRow(r)
                return

    def set_processes(self, procs: list[ProcessInfo] | str) -> None:
        if isinstance(procs, str):
            self.info.setText(procs)
            return
        keep = self.selected()  # survive the refresh every few seconds
        self.model.setRowCount(0)
        for pr in procs:
            row = []
            for text, value in (
                (str(pr.pid), pr.pid),
                (pr.user, pr.user),
                (f"{pr.cpu_percent:.1f}", pr.cpu_percent),
                (f"{pr.mem_percent:.1f}", pr.mem_percent),
                (fmt.human_bytes(pr.rss_bytes), pr.rss_bytes),
                (pr.name, pr.name.lower()),
            ):
                item = QStandardItem(text)
                item.setData(value, Qt.ItemDataRole.UserRole)
                if isinstance(value, int | float):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                row.append(item)
            self.model.appendRow(row)
        self.info.setText(f"{len(procs)} processes · refreshes every {PROCESS_REFRESH_MS // 1000}s")
        if keep is not None:
            self.select_pid(keep[0])
        self._update_button()


class MachineView(QWidget):
    processes_requested = Signal(str)
    action_requested = Signal(str)
    terminal_requested = Signal(str)
    external_terminal_requested = Signal(str)
    # machine id, script, title: one-off terminal session (sudo actions, TD-020)
    terminal_script_requested = Signal(str, str, str)
    diagnose_requested = Signal(str)

    def __init__(self, state: MachineState, parent=None, management=None, monitor=None) -> None:
        super().__init__(parent)
        self.machine_id = state.machine.id
        self.machine_name = state.machine.name
        self.management = management
        self._end_requests: dict[int, tuple[int, str, bool]] = {}
        if management is not None:
            management.finished.connect(self._on_management)
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 20px; font-weight: 600;")
        self.badge = StatusBadge()
        self.action = QPushButton()
        self.action.clicked.connect(lambda: self.action_requested.emit(self.machine_id))
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message.setStyleSheet(f"color: {COLORS['warn']};")

        header = QHBoxLayout()
        header.addWidget(self.title)
        header.addWidget(self.badge)
        header.addStretch(1)
        header.addWidget(self.action)
        terminal = QPushButton("Open terminal")
        terminal.clicked.connect(lambda: self.terminal_requested.emit(self.machine_id))
        external = QPushButton("External terminal")
        external.clicked.connect(lambda: self.external_terminal_requested.emit(self.machine_id))
        diagnose = QPushButton("Check connection")
        diagnose.setToolTip("Step-by-step, read-only connection check")
        diagnose.clicked.connect(lambda: self.diagnose_requested.emit(self.machine_id))
        header.addWidget(diagnose)
        header.addWidget(terminal)
        header.addWidget(external)

        # System information (FR-DASH-03)
        self.info_labels = {
            k: QLabel("–") for k in ("Host", "OS", "Kernel", "CPU", "Uptime", "Processes")
        }
        info_box = QGroupBox("System")
        form = QFormLayout(info_box)
        for key, label in self.info_labels.items():
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(key, label)

        # Resources
        self.cpu = UsageBar()
        self.mem = UsageBar()
        self.swap = UsageBar()
        self.load = QLabel("–")
        self.net = QLabel("–")
        self.cores = QLabel("")
        self.cores.setWordWrap(True)
        self.cores.setStyleSheet(f"color: {COLORS['muted']};")
        res_box = QGroupBox("Resources")
        grid = QGridLayout(res_box)
        rows = (
            ("CPU", self.cpu),
            ("Memory", self.mem),
            ("Swap", self.swap),
            ("Load average", self.load),
            ("Network", self.net),
            ("Cores", self.cores),
        )
        for r, (name, w) in enumerate(rows):
            grid.addWidget(QLabel(name), r, 0)
            grid.addWidget(w, r, 1)
        grid.setColumnStretch(1, 1)

        top = QHBoxLayout()
        top.addWidget(info_box, 2)
        top.addWidget(res_box, 3)

        self.disks = _table(["Mount", "Device", "Type", "Size", "Used", "Free", "Use"])
        self.network = _table(["Interface", "Download", "Upload", "Received", "Sent"])
        self.processes = ProcessTable()
        self.processes.end_requested.connect(self.end_process)
        self.history = HistoryView(self.machine_id)
        name = state.machine.name
        self.services = ServicesView(self.machine_id, name, management)
        self.logs = LogsView(self.machine_id, name, management)
        self.commands = CommandsView(self.machine_id, name, management)
        self.services.logs_requested.connect(self._show_unit_logs)
        for section in (self.services, self.logs, self.commands):
            section.terminal_requested.connect(self.terminal_script_requested)
        self.sections = QTabWidget()
        self.sections.addTab(self.history, "History")
        self.sections.addTab(self.disks, "Storage")
        self.sections.addTab(self.network, "Network")
        self.sections.addTab(self.processes, "Processes")
        self.sections.addTab(self.services, "Services")
        self.sections.addTab(self.logs, "Logs")
        self.sections.addTab(self.commands, "Commands")
        self.files = None
        if monitor is not None and state.machine.kind is MachineKind.SSH:
            self.files = FilesView(self.machine_id, monitor)
            self.sections.addTab(self.files, "Files")
        self.sections.currentChanged.connect(lambda _i: self._section_shown())

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(self.message)
        layout.addLayout(top)
        layout.addWidget(self.sections, 1)

        self._timer = QTimer(self)
        self._timer.setInterval(PROCESS_REFRESH_MS)
        self._timer.timeout.connect(self._maybe_request_processes)
        self._timer.start()
        self.update_state(state)

    # Processes are fetched only while their tab is visible (RES-02: on demand).
    def _processes_visible(self) -> bool:
        return self.isVisible() and self.sections.currentWidget() is self.processes

    def _maybe_request_processes(self) -> None:
        if self._processes_visible():
            self.processes_requested.emit(self.machine_id)

    def _section_shown(self) -> None:
        self._maybe_request_processes()
        current = self.sections.currentWidget()
        # Services and logs load the first time their tab is opened, then on Refresh.
        if current in (self.services, self.logs) and not current.loaded:
            current.refresh()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._section_shown()

    def _show_unit_logs(self, unit: str) -> None:
        self.sections.setCurrentWidget(self.logs)
        self.logs.show_unit(unit)

    # ---- end process (MGMT-01) ------------------------------------------------------------

    def end_process(self, pid: int, name: str, force: bool = False) -> None:
        if self.management is None or pid <= 1:
            return
        how = "force it to stop immediately (SIGKILL)" if force else "ask it to stop (SIGTERM)"
        if not confirm(
            self,
            "Force kill process" if force else "End process",
            f"End {name} (PID {pid}) on {self.machine_name}?\n\nThis will {how}. "
            "Unsaved work in that program may be lost.",
            "Force kill" if force else "End process",
        ):
            return
        self.processes.info.setText(f"Ending {name} ({pid})…")
        request_id = self.management.end_process(self.machine_id, pid, name, force)
        self._end_requests[request_id] = (pid, name, force)

    def _on_management(self, request_id: int, _machine_id: str, payload) -> None:
        context = self._end_requests.pop(request_id, None)
        if context is None:
            return
        pid, name, force = context
        if isinstance(payload, str):
            self.processes.info.setText(payload)
            QMessageBox.warning(self, "End process", payload)
            return
        self.processes.info.setText(payload.message)
        if payload.still_running and not force:
            self.end_process(pid, name, force=True)
        elif payload.needs_root:
            argv = mc.kill_argv(pid, force)
            if offer_sudo(self, self.machine_name, payload.message, argv):
                self.terminal_script_requested.emit(
                    self.machine_id,
                    mc.terminal_script(mc.sudo_argv(argv)),
                    f"sudo kill {pid}",
                )
        elif not payload.ok:
            QMessageBox.warning(self, "End process", payload.message)
        self._maybe_request_processes()

    def set_processes(self, procs) -> None:
        self.processes.set_processes(procs)

    def update_state(self, state: MachineState) -> None:
        if self.files is not None:
            self.files.set_online(state.online)
        m = state.machine
        self.title.setText(m.name)
        self.badge.set_status(state.status)
        st = state.status
        self.message.setText(
            st.message if st.health in (Health.NEEDS_ACTION, Health.RECONNECTING) else ""
        )
        self.message.setVisible(bool(self.message.text()))
        self.action.setText(ACTION_LABELS.get(st.action, "Retry"))
        self.action.setVisible(st.health is Health.NEEDS_ACTION)

        info = state.static
        host = "This computer" if m.kind is MachineKind.LOCAL else m.host
        if info and info.hostname:
            host += f" ({info.hostname})"
        self.info_labels["Host"].setText(host)
        if info:
            self.info_labels["OS"].setText(info.os_name or "–")
            self.info_labels["Kernel"].setText(f"{info.kernel} {info.arch}".strip() or "–")
            self.info_labels["CPU"].setText(
                f"{info.cpu_model or 'Unknown'} · {info.cpu_count} threads"
            )

        snap = state.snapshot
        if snap is None:
            return
        self.info_labels["Uptime"].setText(fmt.uptime(snap.uptime_s))
        self.info_labels["Processes"].setText(str(snap.process_count))
        self.cpu.set_value(snap.cpu_percent)
        self.mem.set_value(
            snap.mem_percent,
            f"{fmt.percent(snap.mem_percent)}  "
            f"({fmt.human_bytes(snap.mem_used)} used, "
            f"{fmt.human_bytes(snap.mem_available)} available of "
            f"{fmt.human_bytes(snap.mem_total)})",
        )
        if snap.swap_total:
            used = snap.swap_total - snap.swap_free
            self.swap.set_value(
                100 * used / snap.swap_total,
                f"{fmt.human_bytes(used)} of {fmt.human_bytes(snap.swap_total)}",
            )
        else:
            self.swap.set_value(None, "No swap")
        self.load.setText("  ".join(f"{v:.2f}" for v in snap.load_avg) + "   (1, 5, 15 min)")
        self.net.setText(
            f"↓ {fmt.human_rate(snap.net_rx_per_s)}   ↑ {fmt.human_rate(snap.net_tx_per_s)}"
        )
        if snap.cpu_core_percent:
            self.cores.setText(
                "  ".join(f"{i}: {v:.0f}%" for i, v in enumerate(snap.cpu_core_percent))
            )

        self.disks.setSortingEnabled(False)
        self.disks.setRowCount(len(snap.disks))
        for r, d in enumerate(snap.disks):
            cells = [
                QTableWidgetItem(d.mountpoint),
                QTableWidgetItem(d.device),
                QTableWidgetItem(d.fstype or "–"),
                _NumItem(fmt.human_bytes(d.total_bytes), d.total_bytes),
                _NumItem(fmt.human_bytes(d.used_bytes), d.used_bytes),
                _NumItem(fmt.human_bytes(d.free_bytes), d.free_bytes),
                _NumItem(f"{d.percent:.0f}%", d.percent),
            ]
            for c, item in enumerate(cells):
                self.disks.setItem(r, c, item)
        self.disks.setSortingEnabled(True)

        self.network.setSortingEnabled(False)
        self.network.setRowCount(len(snap.net))
        live = snap.net_rx_per_s is not None
        for r, n in enumerate(snap.net):
            cells = [
                QTableWidgetItem(n.interface),
                _NumItem(fmt.human_rate(n.rx_bytes_per_s) if live else "–", n.rx_bytes_per_s),
                _NumItem(fmt.human_rate(n.tx_bytes_per_s) if live else "–", n.tx_bytes_per_s),
                _NumItem(fmt.human_bytes(n.rx_total), n.rx_total),
                _NumItem(fmt.human_bytes(n.tx_total), n.tx_total),
            ]
            for c, item in enumerate(cells):
                self.network.setItem(r, c, item)
        self.network.setSortingEnabled(True)
