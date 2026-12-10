"""Overview dashboard: every machine at once (MON-03, FR-DASH-01/03)."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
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
    move_requested = Signal(str, int)  # machine id, -1 (earlier) or +1 (later)
    hide_requested = Signal(str)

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
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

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
        self.alerts = QLabel()
        self.alerts.setWordWrap(True)
        self.alerts.setStyleSheet(f"color: {COLORS['error']}; font-weight: 600;")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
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
        layout.addWidget(self.alerts)
        layout.addWidget(self.message)
        layout.addWidget(self.action)
        self.update_state(state)

    def _context_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction("Open", lambda: self.open_requested.emit(self.machine_id))
        menu.addSeparator()
        menu.addAction("Move earlier", lambda: self.move_requested.emit(self.machine_id, -1))
        menu.addAction("Move later", lambda: self.move_requested.emit(self.machine_id, 1))
        menu.addAction("Hide from overview", lambda: self.hide_requested.emit(self.machine_id))
        menu.exec(self.mapToGlobal(pos))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            event.accept()
            self.open_requested.emit(self.machine_id)
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            event.accept()
            self.open_requested.emit(self.machine_id)
            return
        super().keyPressEvent(event)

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

        self.alerts.setText("  ".join(f"⚠ {t}" for t in state.alerts.values()))
        self.alerts.setVisible(bool(state.alerts))
        needs_action = state.status.health is Health.NEEDS_ACTION
        show_message = state.status.health in (Health.NEEDS_ACTION, Health.RECONNECTING)
        self.message.setText(state.status.message if show_message else "")
        self.message.setVisible(bool(show_message and state.status.message))
        self.action.setText(ACTION_LABELS.get(state.status.action, "Retry"))
        self.action.setVisible(needs_action)


class OverviewPage(QWidget):
    open_requested = Signal(str)
    action_requested = Signal(str)
    layout_changed = Signal(list, list)  # card order (machine ids), hidden machine ids

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cards: dict[str, MachineCard] = {}
        self.order: list[str] = []
        self.hidden: list[str] = []
        self._states: list[MachineState] = []
        self.show_hidden = QPushButton()
        self.show_hidden.clicked.connect(self._unhide_all)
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
        bar = QHBoxLayout()
        bar.setContentsMargins(10, 6, 10, 0)
        hint = QLabel("Click a machine to open it. Right-click to move or hide it.")
        hint.setStyleSheet(f"color: {COLORS['muted']};")
        bar.addWidget(hint)
        bar.addStretch(1)
        bar.addWidget(self.show_hidden)
        layout.addLayout(bar)
        layout.addWidget(scroll)
        self._columns = 3

    def set_layout(self, order: list[str], hidden: list[str]) -> None:
        self.order, self.hidden = list(order), list(hidden)

    def set_machines(self, states: list[MachineState]) -> None:
        self._states = list(states)
        for card in self.cards.values():
            card.setParent(None)
            card.deleteLater()
        self.cards = {}
        rank = {mid: i for i, mid in enumerate(self.order)}
        ordered = sorted(
            enumerate(states), key=lambda p: rank.get(p[1].machine.id, len(rank) + p[0])
        )
        shown = [s for _, s in ordered if s.machine.id not in self.hidden]
        for i, state in enumerate(shown):
            card = MachineCard(state)
            card.open_requested.connect(self.open_requested)
            card.action_requested.connect(self.action_requested)
            card.move_requested.connect(self._move)
            card.hide_requested.connect(self._hide)
            self.cards[state.machine.id] = card
            self._grid.addWidget(card, i // self._columns, i % self._columns)
        hidden = sum(1 for s in states if s.machine.id in self.hidden)
        self.show_hidden.setText(f"Show hidden machines ({hidden})")
        self.show_hidden.setVisible(hidden > 0)
        self.empty.setVisible(not shown)

    def visible_order(self) -> list[str]:
        return list(self.cards)

    def _ids(self) -> list[str]:
        rank = {mid: i for i, mid in enumerate(self.order)}
        ids = [s.machine.id for s in self._states]
        return sorted(ids, key=lambda m: rank.get(m, len(rank) + ids.index(m)))

    def _move(self, machine_id: str, step: int) -> None:
        ids = [m for m in self._ids() if m not in self.hidden]
        i = ids.index(machine_id)
        j = max(0, min(len(ids) - 1, i + step))
        ids[i], ids[j] = ids[j], ids[i]
        self.order = ids + [m for m in self._ids() if m in self.hidden]
        self._changed()

    def _hide(self, machine_id: str) -> None:
        if machine_id not in self.hidden:
            self.hidden.append(machine_id)
        self._changed()

    def _unhide_all(self) -> None:
        self.hidden = []
        self._changed()

    def _changed(self) -> None:
        self.set_machines(self._states)
        self.layout_changed.emit(list(self.order), list(self.hidden))

    def update_state(self, state: MachineState) -> None:
        card = self.cards.get(state.machine.id)
        if card is not None:
            card.update_state(state)
