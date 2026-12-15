"""Build the command line a terminal session runs for a machine (pure, testable)."""

from __future__ import annotations

import os
import pwd
import shlex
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


def session_command(
    machine: Machine, script: str | None = None, *, ssh_keepalive: bool = False
) -> tuple[str, list[str]]:
    """(program, args) for a terminal session.

    Without ``script``: the user's login shell (local) or ``ssh host``. With ``script``:
    a one-off session that runs it with ``sh`` (used for actions the user chose to run
    with sudo, where they type the password into sudo in this terminal; TD-020).
    """
    if machine.kind is MachineKind.LOCAL:
        return (user_shell(), []) if script is None else ("/bin/sh", ["-c", script])
    ssh = shutil.which("ssh") or "ssh"
    args = ssh_args(machine)
    if ssh_keepalive:
        args[:0] = [
            "-o", "ServerAliveInterval=30",
            "-o", "IgnoreUnknown=ChannelTimeout",  # Older OpenSSH clients lack ChannelTimeout.
            "-o", "ChannelTimeout=none",
        ]  # fmt: skip
    if script is None:
        return ssh, args
    # -t: sudo needs a terminal to ask for the password.
    return ssh, ["-t", *args, "sh -c " + shlex.quote(script)]
