"""Build the command line a terminal session runs for a machine (pure, testable)."""

from __future__ import annotations

import os
import pwd
import shutil
from pathlib import Path

from ssh_panel.config.models import Machine, MachineKind


def user_shell() -> str:
    shell = os.environ.get("SHELL", "")
    if not shell:
        try:
            shell = pwd.getpwuid(os.getuid()).pw_shell
        except KeyError:
            shell = ""
    return shell if shell and os.access(shell, os.X_OK) else "/bin/sh"


def ssh_args(machine: Machine) -> list[str]:
    """Arguments for ``ssh`` that reach ``machine``, honouring explicit fields.

    Empty fields are left to ``~/.ssh/config``, exactly like the monitoring connection.
    Never adds ``sudo`` or a remote command: the user gets their normal login shell as
    the configured SSH user (FR-TERM-11/12).
    """
    if machine.kind is not MachineKind.SSH:
        raise ValueError("ssh_args is only for remote machines")
    args: list[str] = []
    if machine.port is not None:
        args += ["-p", str(machine.port)]
    if machine.user:
        args += ["-l", machine.user]
    if machine.key_path:
        args += ["-i", str(Path(machine.key_path).expanduser())]
    # "--" stops option parsing, so a host can never be read as an ssh option.
    return [*args, "--", machine.host]


def session_command(machine: Machine) -> tuple[str, list[str]]:
    """(program, args) for an embedded session."""
    if machine.kind is MachineKind.LOCAL:
        return user_shell(), []
    return shutil.which("ssh") or "ssh", ssh_args(machine)
