"""History tab of a machine: CPU, memory, network and disk graphs (HIST-02)."""

from __future__ import annotations

import time

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ssh_panel.history.store import DISK_EVERY_S
from ssh_panel.ui import format as fmt
from ssh_panel.ui.chart import Series, TimeSeriesChart
from ssh_panel.ui.theme import COLORS

WINDOWS = (
    ("Last 15 minutes", 15 * 60),
    ("Last 30 minutes", 30 * 60),
    ("Last hour", 3600),
    ("Last 6 hours", 6 * 3600),
    ("Last 24 hours", 86400),
    ("Last 7 days", 7 * 86400),
    ("Last 30 days", 30 * 86400),
    ("Last year", 365 * 86400),
)
REFRESH_MS = 10_000
PALETTE = ("#5ea2ff", "#3fb950", "#d29922", "#f778ba", "#a371f7", "#39c5cf")


class HistoryView(QWidget):
    # machine id, window seconds
    series_requested = Signal(str, float)
    disks_requested = Signal(str, float)

    def __init__(self, machine_id: str, parent=None) -> None:
        super().__init__(parent)
        self.machine_id = machine_id
        self.range = QComboBox()
        for label, seconds in WINDOWS:
            self.range.addItem(label, seconds)
        self.range.setCurrentIndex(self.range.findData(3600))
        self.range.currentIndexChanged.connect(lambda _i: self.refresh())
        note = QLabel("History is recorded while ssh-panel is running.")
        note.setStyleSheet(f"color: {COLORS['muted']};")
        top = QHBoxLayout()
        top.addWidget(QLabel("Show"))
        top.addWidget(self.range)
        top.addStretch(1)
        top.addWidget(note)
        self.cpu = TimeSeriesChart("CPU")
        self.mem = TimeSeriesChart("Memory")
        self.net = TimeSeriesChart("Network", y_max=None, formatter=fmt.human_rate)
        self.disk = TimeSeriesChart("Disk usage", sample_every_s=DISK_EVERY_S)
        grid = QGridLayout()
        grid.addWidget(self.cpu, 0, 0)
        grid.addWidget(self.mem, 0, 1)
        grid.addWidget(self.net, 1, 0)
        grid.addWidget(self.disk, 1, 1)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addLayout(grid, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._refresh_if_visible)
        self._timer.start()

    @property
    def window_s(self) -> float:
        return float(self.range.currentData())

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh()

    def _refresh_if_visible(self) -> None:
        if self.isVisible():
            self.refresh()

    def refresh(self) -> None:
        self.series_requested.emit(self.machine_id, self.window_s)
        self.disks_requested.emit(self.machine_id, self.window_s)

    def set_series(self, series: dict) -> None:
        end = time.time()
        start = end - self.window_s
        self.cpu.set_data([Series("CPU", PALETTE[0], series.get("cpu", []))], start, end)
        self.mem.set_data([Series("Memory", PALETTE[1], series.get("mem_pct", []))], start, end)
        self.net.set_data(
            [
                Series("Download", PALETTE[0], series.get("net_rx", [])),
                Series("Upload", PALETTE[2], series.get("net_tx", [])),
            ],
            start,
            end,
        )

    def set_disks(self, disks: dict) -> None:
        end = time.time()
        start = end - self.window_s
        self.disk.set_data(
            [
                Series(mount, PALETTE[i % len(PALETTE)], pts)
                for i, (mount, pts) in enumerate(sorted(disks.items()))
            ],
            start,
            end,
        )
