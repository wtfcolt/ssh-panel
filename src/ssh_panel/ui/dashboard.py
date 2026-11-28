"""Overview dashboard: every machine at once (MON-03, FR-DASH-01/03)."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.config.models import MachineKind
from ssh_panel.monitoring.models import Health
from ssh_panel.ui import format as fmt
from ssh_panel.ui.state import MachineState
from ssh_panel.ui.theme import COLORS
from ssh_panel.ui.widgets import StatusBadge, UsageBar

ACTION_LABELS = {
    "host_key_unknown": "Review host key…",
    "host_key_changed": "Host key changed…",
    "passphrase": "Enter key passphrase…",
    "auth": "Retry",
    "other": "Retry",
}


class MachineCard(QFrame):
    open_requested = Signal(str)  # machine id
    action_requested = Signal(str)  # machine id

    def __init__(self, state: MachineState, parent=None) -> None:
        super().__init__(parent)
        self.machine_id = state.machine.id
        self.setObjectName("machineCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            f"#machineCard {{ background: {COLORS['alt_base']}; border: 1px solid"
            f" {COLORS['button']}; border-radius: 8px; }}"
        )
        self.setMinimumWidth(300)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.title = QLabel()
        self.title.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.subtitle = QLabel()
        self.subtitle.setStyleSheet(f"color: {COLORS['muted']};")
        self.badge = StatusBadge()
        self.cpu = UsageBar()
        self.mem = UsageBar()
        self.disk = UsageBar()
        self.details = QLabel()
        self.details.setStyleSheet(f"color: {COLORS['muted']};")
        self.details.setWordWrap(True)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setStyleSheet(f"color: {COLORS['warn']};")
        self.action = QPushButton()
        self.action.clicked.connect(lambda: self.action_requested.emit(self.machine_id))

        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.badge)
        grid = QGridLayout()
        for row, (label, bar) in enumerate(
            (("CPU", self.cpu), ("Memory", self.mem), ("Disk", self.disk))
        ):
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(bar, row, 1)
        grid.setColumnStretch(1, 1)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.subtitle)
        layout.addLayout(grid)
        layout.addWidget(self.details)
        layout.addWidget(self.message)
        layout.addWidget(self.action)
        self.update_state(state)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        self.open_requested.emit(self.machine_id)
        super().mouseDoubleClickEvent(event)

    def update_state(self, state: MachineState) -> None:
        m = state.machine
        self.title.setText(m.name)
        where = "This computer" if m.kind is MachineKind.LOCAL else m.host
        if state.static and state.static.os_name:
            where += f" · {state.static.os_name}"
        self.subtitle.setText(where)
        self.badge.set_status(state.status)

        snap = state.snapshot
        stale = not state.online and snap is not None
        if snap is None:
            last = state.last_known
            if last:
                self.cpu.set_value(last.get("cpu"))
                self.mem.set_value(last.get("mem_pct"))
                self.disk.set_value(last.get("disk_pct"))
                seen = time.strftime("%Y-%m-%d %H:%M", time.localtime(last["ts"]))
                self.details.setText(f"<i>Last known values from {seen} (not live)</i>")
            else:
                for bar in (self.cpu, self.mem, self.disk):
                    bar.set_value(None)
                self.details.setText("No data yet")
        else:
            self.cpu.set_value(snap.cpu_percent)
            self.mem.set_value(
                snap.mem_percent,
                f"{fmt.percent(snap.mem_percent)}  ({fmt.human_bytes(snap.mem_used)} of"
                f" {fmt.human_bytes(snap.mem_total)})",
            )
            fullest = max(snap.disks, key=lambda d: d.percent, default=None)
            if fullest:
                self.disk.set_value(
                    fullest.percent, f"{fullest.percent:.0f}%  {fullest.mountpoint}"
                )
            else:
                self.disk.set_value(None)
            load = " ".join(f"{v:.2f}" for v in snap.load_avg)
            self.details.setText(
                f"Load {load} · Up {fmt.uptime(snap.uptime_s)} · {snap.process_count} processes"
                f"<br>Network ↓ {fmt.human_rate(snap.net_rx_per_s)}"
                f" ↑ {fmt.human_rate(snap.net_tx_per_s)}"
                + ("<br><i>Last known values (not live)</i>" if stale else "")
            )

        needs_action = state.status.health is Health.NEEDS_ACTION
        show_message = state.status.health in (Health.NEEDS_ACTION, Health.RECONNECTING)
        self.message.setText(state.status.message if show_message else "")
        self.message.setVisible(bool(show_message and state.status.message))
        self.action.setText(ACTION_LABELS.get(state.status.action, "Retry"))
        self.action.setVisible(needs_action)


class OverviewPage(QWidget):
    open_requested = Signal(str)
    action_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cards: dict[str, MachineCard] = {}
        self._grid = QGridLayout()
        self._grid.setSpacing(12)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.addLayout(self._grid)
        inner_layout.addStretch(1)
        self.empty = QLabel("No machines configured. Use Machines → Manage machines to add one.")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inner_layout.addWidget(self.empty)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(inner)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)
        self._columns = 3

    def set_machines(self, states: list[MachineState]) -> None:
        for card in self.cards.values():
            card.setParent(None)
            card.deleteLater()
        self.cards = {}
        for i, state in enumerate(states):
            card = MachineCard(state)
            card.open_requested.connect(self.open_requested)
            card.action_requested.connect(self.action_requested)
            self.cards[state.machine.id] = card
            self._grid.addWidget(card, i // self._columns, i % self._columns)
        self.empty.setVisible(not states)

    def update_state(self, state: MachineState) -> None:
        card = self.cards.get(state.machine.id)
        if card is not None:
            card.update_state(state)
