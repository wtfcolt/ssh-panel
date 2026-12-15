"""Open a machine in the user's own terminal application (TERM-04, FR-TERM-10)."""

from __future__ import annotations

import shlex
import shutil

from PySide6.QtCore import QProcess

from ssh_panel.config.models import Machine
from ssh_panel.terminal.commands import session_command

# (executable, arguments placed before the command to run). Order is the preference
# when the user has not chosen one. x-terminal-emulator is the Debian/Ubuntu/Mint
# system default and accepts -e per Debian policy.
KNOWN_TERMINALS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("x-terminal-emulator", ("-e",)),
    ("gnome-terminal", ("--",)),
    ("konsole", ("-e",)),
    ("xfce4-terminal", ("-x",)),
    ("mate-terminal", ("-x",)),
    ("tilix", ("-e",)),
    ("kitty", ()),
    ("alacritty", ("-e",)),
    ("foot", ()),
    ("xterm", ("-e",)),
)


class NoTerminalFound(RuntimeError):
    pass


def external_command(
    machine: Machine, preferred: str = "", *, ssh_keepalive: bool = False
) -> list[str]:
    """The full argv to launch, e.g. ``['x-terminal-emulator', '-e', 'ssh', '--', 'server']``.

    ``preferred`` is a user setting such as ``"konsole -e"`` (the command is appended).
    """
    program, args = session_command(machine, ssh_keepalive=ssh_keepalive)
    if preferred.strip():
        return [*shlex.split(preferred), program, *args]
    for exe, prefix in KNOWN_TERMINALS:
        if shutil.which(exe):
            return [exe, *prefix, program, *args]
    raise NoTerminalFound(
        "No terminal application found. Install one (for example gnome-terminal) or set "
        "your terminal command in the settings."
    )


def open_external(
    machine: Machine, preferred: str = "", *, ssh_keepalive: bool = False
) -> list[str]:
    argv = external_command(machine, preferred, ssh_keepalive=ssh_keepalive)
    ok, _pid = QProcess.startDetached(argv[0], argv[1:])
    if not ok:
        raise NoTerminalFound(f"Could not start {argv[0]}")
    return argv
