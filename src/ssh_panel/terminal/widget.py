"""One embedded terminal session (TERM-01, TERM-03) behind a small interface, so the
widget library can be swapped if needed (RISK-05, fallback termqt)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import QLabel, QMenu, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from ssh_panel.config.models import Machine, MachineKind
from ssh_panel.terminal.commands import session_command
from ssh_panel.ui.theme import COLORS

try:
    from pyside6_qtermwidget import QTermWidget
except ImportError as exc:  # pragma: no cover - depends on the environment
    QTermWidget = None
    IMPORT_ERROR = str(exc)
else:
    IMPORT_ERROR = ""

COLOR_SCHEME = "DarkPastels"
HISTORY_LINES = 10000


def terminal_available() -> bool:
    return QTermWidget is not None


class TerminalSession(QWidget):
    """A terminal for one machine, with optional retained output after exit."""

    title_changed = Signal(str)
    ended = Signal()

    def __init__(
        self,
        machine: Machine,
        parent=None,
        script: str | None = None,
        title: str = "",
        *,
        retain_output: bool = False,
        ssh_keepalive: bool = False,
    ) -> None:
        super().__init__(parent)
        self.machine = machine
        self.script = script  # one-off command session (TD-020) instead of a shell
        self.title = title
        self.retain_output = retain_output
        self.ssh_keepalive = ssh_keepalive
        self.term = None
        self._running = False
        self.stack = QStackedWidget()
        self.ended_page = QWidget()
        self.ended_label = QLabel()
        self.ended_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.ended_label.setWordWrap(True)
        self.reconnect_button = QPushButton("Reconnect")
        self.reconnect_button.clicked.connect(self.start)
        ended_layout = QVBoxLayout(self.ended_page)
        ended_layout.addStretch(1)
        ended_layout.addWidget(self.ended_label)
        ended_layout.addWidget(self.reconnect_button, alignment=Qt.AlignmentFlag.AlignCenter)
        ended_layout.addStretch(1)
        self.stack.addWidget(self.ended_page)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)

        self.copy_action = QAction("Copy", self)
        self.copy_action.setShortcut(QKeySequence("Ctrl+Shift+C"))
        self.copy_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.copy_action.triggered.connect(self.copy)
        self.paste_action = QAction("Paste", self)
        self.paste_action.setShortcut(QKeySequence("Ctrl+Shift+V"))
        self.paste_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.paste_action.triggered.connect(self.paste)
        self.addActions([self.copy_action, self.paste_action])

        if not terminal_available():
            self._show_ended(f"Embedded terminal unavailable: {IMPORT_ERROR}", can_retry=False)
            return
        self.start()

    @property
    def label(self) -> str:
        if self.title:
            return f"{self.machine.name}: {self.title}"
        kind = "local" if self.machine.kind is MachineKind.LOCAL else "ssh"
        return f"{self.machine.name} ({kind})"

    def start(self) -> None:
        """Start (or restart) the shell / ssh process in a fresh terminal widget."""
        if not terminal_available():
            return
        if self.term is not None:
            self.stack.removeWidget(self.term)
            self.term.deleteLater()
        program, args = session_command(self.machine, self.script, ssh_keepalive=self.ssh_keepalive)
        term = QTermWidget(0)  # 0: do not start a shell before we configure it
        term.setColorScheme(COLOR_SCHEME)
        font = QFont("Monospace")
        font.setStyleHint(QFont.StyleHint.TypeWriter)
        font.setPointSize(11)
        term.setTerminalFont(font)
        term.setHistorySize(HISTORY_LINES)
        term.setShellProgram(program)
        term.setArgs(args)
        term.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        term.customContextMenuRequested.connect(self._context_menu)
        term.finished.connect(self._on_finished)
        term.titleChanged.connect(lambda: self.title_changed.emit(self.label))
        self.term = term
        self.stack.addWidget(term)
        self.stack.setCurrentWidget(term)
        self._running = True
        self.paste_action.setEnabled(True)
        term.startShellProgram()
        term.setFocus()

    def _context_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction(self.copy_action)
        menu.addAction(self.paste_action)
        menu.exec(self.term.mapToGlobal(pos))

    def _on_finished(self) -> None:
        self._running = False
        self.paste_action.setEnabled(False)
        if not self.retain_output:
            if self.script is not None:
                self._show_ended(f"{self.label}: finished. You can close this tab.", can_retry=True)
                self.reconnect_button.setText("Run again")
            else:
                what = "Shell" if self.machine.kind is MachineKind.LOCAL else "SSH session"
                self._show_ended(f"{what} to {self.machine.name} ended.", can_retry=True)
        self.ended.emit()

    def _show_ended(self, text: str, can_retry: bool) -> None:
        self.ended_label.setText(text)
        self.ended_label.setStyleSheet(f"color: {COLORS['muted']}; font-size: 14px;")
        self.reconnect_button.setVisible(can_retry)
        self.stack.setCurrentWidget(self.ended_page)

    @property
    def running(self) -> bool:
        return self._running

    def copy(self) -> None:
        if self.term is not None:
            self.term.copyClipboard()

    def paste(self) -> None:
        if self.term is not None:
            self.term.pasteClipboard()

    def send_text(self, text: str) -> None:
        """Used by tests only. Never used to run commands on the user's behalf."""
        if self.term is not None:
            self.term.sendText(text)

    def close_session(self) -> None:
        self._running = False
        if self.term is not None:
            self.term.finished.disconnect(self._on_finished)
            self.term.close()
            self.term.deleteLater()
            self.term = None
