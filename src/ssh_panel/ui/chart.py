"""A small time-series line chart drawn with QPainter (HIST-02). No extra dependency."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ssh_panel.ui.theme import COLORS


@dataclass
class Series:
    label: str
    color: str
    points: list[tuple[float, float]]  # (unix time, value)


def _time_label(ts: float, span: float) -> str:
    fmt = "%H:%M" if span <= 2 * 86400 else ("%a %d" if span <= 14 * 86400 else "%d %b")
    return time.strftime(fmt, time.localtime(ts))


class TimeSeriesChart(QWidget):
    def __init__(
        self,
        title: str,
        y_max: float | None = 100.0,
        formatter: Callable[[float], str] = lambda v: f"{v:.0f}%",
        parent=None,
        sample_every_s: float = 30.0,
    ):
        super().__init__(parent)
        self.title = title
        self.fixed_max = y_max
        self.formatter = formatter
        # Points further apart than this (or 1/60 of the window) are not joined by a line.
        self.min_gap_s = 2 * sample_every_s
        self.series: list[Series] = []
        self.window: tuple[float, float] = (time.time() - 3600, time.time())
        self._hover_x: float | None = None
        self.setMouseTracking(True)
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, series: list[Series], start: float, end: float) -> None:
        self.series = series
        self.window = (start, end)
        self.update()

    def has_data(self) -> bool:
        return any(s.points for s in self.series)

    def _y_max(self) -> float:
        if self.fixed_max is not None:
            return self.fixed_max
        peak = max((v for s in self.series for _, v in s.points), default=0.0)
        if peak <= 0:
            return 1.0
        # Round up to 1, 2 or 5 x 10^n for tidy gridlines.
        magnitude = 10 ** (len(str(int(peak))) - 1) if peak >= 1 else 1
        for m in (1, 2, 5, 10):
            if peak <= m * magnitude:
                return m * magnitude
        return peak

    def _plot_rect(self) -> QRectF:
        return QRectF(56, 26, max(10, self.width() - 66), max(10, self.height() - 50))

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self._hover_x = event.position().x()
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover_x = None
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(COLORS["alt_base"]))
        muted, text, grid = (
            QColor(COLORS["muted"]),
            QColor(COLORS["text"]),
            QColor(COLORS["button"]),
        )
        small = QFont(self.font())
        small.setPointSizeF(max(7.0, self.font().pointSizeF() - 1))
        p.setPen(text)
        p.drawText(QRectF(10, 4, self.width() - 20, 20), Qt.AlignmentFlag.AlignLeft, self.title)
        # Legend
        x = self.width() - 10
        p.setFont(small)
        for s in reversed(self.series):
            w = p.fontMetrics().horizontalAdvance(s.label) + 22
            x -= w
            p.fillRect(QRectF(x, 10, 10, 3), QColor(s.color))
            p.setPen(muted)
            p.drawText(QPointF(x + 14, 16), s.label)
        r = self._plot_rect()
        start, end = self.window
        span = max(1.0, end - start)
        y_max = self._y_max()
        # Grid and y labels
        for i in range(5):
            y = r.bottom() - r.height() * i / 4
            p.setPen(QPen(grid, 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(muted)
            p.drawText(
                QRectF(0, y - 8, r.left() - 6, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                self.formatter(y_max * i / 4),
            )
        # x labels
        for i in range(5):
            ts = start + span * i / 4
            x = r.left() + r.width() * i / 4
            # Keep the first and last labels inside the widget.
            box, align = QRectF(x - 40, r.bottom() + 4, 80, 16), Qt.AlignmentFlag.AlignHCenter
            if i == 0:
                box, align = QRectF(x, r.bottom() + 4, 80, 16), Qt.AlignmentFlag.AlignLeft
            elif i == 4:
                box, align = QRectF(x - 80, r.bottom() + 4, 80, 16), Qt.AlignmentFlag.AlignRight
            p.drawText(box, align, _time_label(ts, span))
        if not self.has_data():
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "No history yet")
            return

        def to_xy(ts: float, v: float) -> QPointF:
            return QPointF(
                r.left() + r.width() * (ts - start) / span,
                r.bottom() - r.height() * min(v, y_max) / y_max,
            )

        # Break the line where data is missing (app closed, machine down).
        gap = max(span / 60, self.min_gap_s)
        p.setClipRect(r)
        for s in self.series:
            color = QColor(s.color)
            for segment in _segments(s.points, gap):
                pts = [to_xy(ts, v) for ts, v in segment]
                if len(pts) == 1:  # a lone sample would be invisible as a path
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(color)
                    p.drawEllipse(pts[0], 2.2, 2.2)
                    continue
                path = QPainterPath(pts[0])
                for pt in pts[1:]:
                    path.lineTo(pt)
                p.setPen(QPen(color, 1.6))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
        p.setClipping(False)
        # Hover readout
        if self._hover_x is not None and r.left() <= self._hover_x <= r.right():
            ts = start + span * (self._hover_x - r.left()) / r.width()
            p.setPen(QPen(muted, 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._hover_x, r.top()), QPointF(self._hover_x, r.bottom()))
            lines = [time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))]
            for s in self.series:
                if s.points:
                    nearest = min(s.points, key=lambda pt: abs(pt[0] - ts))
                    if abs(nearest[0] - ts) <= gap:
                        lines.append(f"{s.label}: {self.formatter(nearest[1])}")
            box_w = max(p.fontMetrics().horizontalAdvance(t) for t in lines) + 12
            box_h = 16 * len(lines) + 6
            bx = min(self._hover_x + 8, self.width() - box_w - 4)
            p.fillRect(QRectF(bx, r.top() + 4, box_w, box_h), QColor(COLORS["base"]))
            p.setPen(text)
            for i, t in enumerate(lines):
                p.drawText(QPointF(bx + 6, r.top() + 18 + 16 * i), t)


def _segments(points: list[tuple[float, float]], gap: float) -> list[list[tuple[float, float]]]:
    """Split points into runs where neighbours are at most ``gap`` seconds apart."""
    out: list[list[tuple[float, float]]] = []
    last_ts = None
    for ts, v in points:
        if last_ts is None or ts - last_ts > gap:
            out.append([])
        out[-1].append((ts, v))
        last_ts = ts
    return out
