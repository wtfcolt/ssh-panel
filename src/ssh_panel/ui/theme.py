"""Dark theme (UX-01, TD-007): Fusion style plus a dark palette, independent of the
desktop's own theme."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# Base colours; kept here so later widgets (charts, status badges) can reuse them.
COLORS = {
    "window": "#1e2127",
    "base": "#16181d",
    "alt_base": "#22252b",
    "text": "#e6e6e6",
    "muted": "#8b929e",
    "button": "#2a2e36",
    "highlight": "#3d7bd9",
    "link": "#5ea2ff",
    "ok": "#3fb950",
    "warn": "#d29922",
    "error": "#f85149",
}


def apply_dark_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    c = {k: QColor(v) for k, v in COLORS.items()}
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, c["window"])
    p.setColor(QPalette.ColorRole.WindowText, c["text"])
    p.setColor(QPalette.ColorRole.Base, c["base"])
    p.setColor(QPalette.ColorRole.AlternateBase, c["alt_base"])
    p.setColor(QPalette.ColorRole.ToolTipBase, c["alt_base"])
    p.setColor(QPalette.ColorRole.ToolTipText, c["text"])
    p.setColor(QPalette.ColorRole.PlaceholderText, c["muted"])
    p.setColor(QPalette.ColorRole.Text, c["text"])
    p.setColor(QPalette.ColorRole.Button, c["button"])
    p.setColor(QPalette.ColorRole.ButtonText, c["text"])
    p.setColor(QPalette.ColorRole.BrightText, c["error"])
    p.setColor(QPalette.ColorRole.Link, c["link"])
    p.setColor(QPalette.ColorRole.Highlight, c["highlight"])
    p.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    for role in (
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.WindowText,
    ):
        p.setColor(QPalette.ColorGroup.Disabled, role, c["muted"])
    app.setPalette(p)
