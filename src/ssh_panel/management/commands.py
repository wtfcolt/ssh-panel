"""Build management scripts and parse their output (pure, testable; TD-020).

Every script runs with ``sh -s`` as the configured SSH user (or the local user).
Nothing here adds ``sudo``: when an action needs root, the caller offers
:func:`sudo_argv` in an embedded terminal, where the user types the password into
sudo itself.
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass

from ssh_panel.monitoring.parsers import SECTION_MARK, split_sections

SERVICE_ACTIONS = ("start", "stop", "restart")
_UNIT_RE = re.compile(r"^[A-Za-z0-9:_.\\@-]+\.service$")
# Phrases systemctl, polkit, and kill print when the SSH user lacks permission.
_DENIED = (
    "interactive authentication required",
    "access denied",
    "operation not permitted",
    "permission denied",
    "authentication is required",
    "not authorized",
)
NO_SYSTEMD = "@@ssh-panel-no-systemd"


@dataclass(frozen=True)
class Outcome:
    """Result of one action, shown to the user."""

    ok: bool
    message: str
    needs_root: bool = False
    still_running: bool = False


@dataclass(frozen=True)
class ServiceInfo:
    unit: str
    load: str
    active: str
    sub: str
    description: str
    file_state: str = ""  # enabled, disabled, static, ... ("" if unknown)

    @property
    def name(self) -> str:
        return self.unit.removesuffix(".service")


@dataclass(frozen=True)
class LogEntry:
    timestamp: float  # unix seconds
    priority: int  # 0 emerg .. 7 debug
    source: str  # unit or syslog identifier
    pid: str
    message: str


PRIORITY_NAMES = ("emerg", "alert", "crit", "err", "warning", "notice", "info", "debug")


def denied(text: str) -> bool:
    low = text.lower()
    return any(phrase in low for phrase in _DENIED)


def valid_unit(unit: str) -> bool:
    return bool(_UNIT_RE.match(unit)) and not unit.startswith("-")


def _check_unit(unit: str) -> str:
    if not valid_unit(unit):
        raise ValueError(f"Not a service unit name: {unit!r}")
    return unit


def _check_pid(pid: int) -> int:
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1:
        raise ValueError(f"Refusing to signal PID {pid!r}")
    return pid


# ---- processes (MGMT-01) --------------------------------------------------------------

END_WAIT_S = 3


def end_process_script(pid: int, force: bool = False) -> str:
    """Send TERM (or KILL), then wait up to END_WAIT_S for the process to exit."""
    pid = _check_pid(pid)
    sig = "KILL" if force else "TERM"
    tries = END_WAIT_S * 10
    # A process that has exited but was not yet reaped by its parent is a zombie: it
    # still answers kill -0, so read its state from /proc instead.
    return (
        f"kill -{sig} {pid} || exit $?\n"
        "alive() { st=$(sed 's/.*) //' /proc/$1/stat 2>/dev/null | cut -c1); "
        '[ -n "$st" ] && [ "$st" != Z ] && [ "$st" != X ]; }\n'
        f"i=0; while [ $i -lt {tries} ] && alive {pid}; do "
        "sleep 0.1 2>/dev/null || sleep 1; i=$((i+1)); done\n"
        f"if alive {pid}; then echo still-running; else echo ended; fi\n"
    )


def parse_end_process(pid: int, name: str, exit_status: int | None, out: str, err: str):
    if exit_status not in (0, None) or "ended" not in out and "still-running" not in out:
        text = err.strip() or out.strip() or f"exit status {exit_status}"
        if "no such process" in text.lower():
            return Outcome(True, f"{name} ({pid}) had already exited.")
        if denied(text):
            return Outcome(
                False,
                f"Not allowed to end {name} ({pid}) as your user: {text}",
                needs_root=True,
            )
        return Outcome(False, f"Could not end {name} ({pid}): {text}")
    if "still-running" in out:
        return Outcome(
            False,
            f"{name} ({pid}) is still running {END_WAIT_S} s after the request to stop.",
            still_running=True,
        )
    return Outcome(True, f"{name} ({pid}) ended.")


def kill_argv(pid: int, force: bool = False) -> list[str]:
    return ["kill", "-KILL" if force else "-TERM", str(_check_pid(pid))]


# ---- services (MGMT-02) ---------------------------------------------------------------

SERVICES_SCRIPT = f"""\
command -v systemctl >/dev/null 2>&1 || {{ echo '{NO_SYSTEMD}'; exit 0; }}
export LC_ALL=C SYSTEMD_COLORS=0
echo '{SECTION_MARK}units'
systemctl list-units --type=service --all --plain --no-legend --no-pager 2>&1
echo '{SECTION_MARK}files'
systemctl list-unit-files --type=service --no-legend --no-pager 2>&1
"""


def parse_services(stdout: str) -> list[ServiceInfo] | str:
    """Parse SERVICES_SCRIPT output, or return an error text."""
    if NO_SYSTEMD in stdout:
        return "systemd was not found on this machine. Service management needs systemd."
    sections = split_sections(stdout)
    if "units" not in sections:
        return stdout.strip()[:300] or "No output from systemctl"
    units = sections["units"]
    if "has not been booted with systemd" in units or "Failed to connect to bus" in units:
        return (
            "systemd is installed but not running on this machine (for example inside a "
            "container), so services cannot be listed."
        )
    file_state: dict[str, str] = {}
    for line in sections.get("files", "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(".service"):
            file_state[parts[0]] = parts[1]
    services: dict[str, ServiceInfo] = {}
    for line in sections["units"].splitlines():
        parts = line.lstrip("●*× ").split(None, 4)
        if len(parts) < 4 or not parts[0].endswith(".service"):
            continue
        unit, load, active, sub = parts[:4]
        if load == "not-found":
            continue  # only referenced by another unit; nothing installed to manage
        desc = parts[4] if len(parts) > 4 else ""
        services[unit] = ServiceInfo(unit, load, active, sub, desc, file_state.get(unit, ""))
    # Installed services that are not loaded right now (for example disabled ones).
    for unit, state in file_state.items():
        if unit not in services and "@" not in unit:
            services[unit] = ServiceInfo(unit, "not loaded", "inactive", "dead", "", state)
    return sorted(services.values(), key=lambda s: s.unit.lower())


def service_action_script(unit: str, action: str) -> str:
    if action not in SERVICE_ACTIONS:
        raise ValueError(f"Unknown service action {action!r}")
    unit = shlex.quote(_check_unit(unit))
    # --no-ask-password: never wait for a polkit password prompt nobody can see.
    return (
        "export LC_ALL=C SYSTEMD_COLORS=0\n"
        f"systemctl --no-ask-password {action} -- {unit} 2>&1 || exit $?\n"
        f"systemctl is-active -- {unit} 2>&1 || true\n"
    )


def parse_service_action(unit: str, action: str, exit_status, out: str, err: str) -> Outcome:
    text = (out + "\n" + err).strip()
    if exit_status not in (0, None):
        if denied(text):
            return Outcome(False, f"Your user may not {action} {unit}: {text}", needs_root=True)
        return Outcome(False, f"Could not {action} {unit}: {text or f'exit {exit_status}'}")
    state = text.splitlines()[-1] if text else "unknown"
    return Outcome(True, f"{action.capitalize()} {unit}: now {state}.")


def service_argv(unit: str, action: str) -> list[str]:
    if action not in SERVICE_ACTIONS:
        raise ValueError(f"Unknown service action {action!r}")
    return ["systemctl", action, "--", _check_unit(unit)]


# ---- logs (MGMT-03) -------------------------------------------------------------------

LOG_FIELDS = "PRIORITY,SYSLOG_IDENTIFIER,_SYSTEMD_UNIT,_PID,MESSAGE"


def journal_script(unit: str | None = None, max_priority: int | None = None, lines: int = 300):
    args = ["journalctl", "--no-pager", "-o", "json", f"--output-fields={LOG_FIELDS}"]
    args += ["-n", str(max(1, min(int(lines), 5000)))]
    if max_priority is not None:
        args += ["-p", str(max(0, min(int(max_priority), 7)))]
    if unit:
        args += ["-u", _check_unit(unit)]
    return (
        f"command -v journalctl >/dev/null 2>&1 || {{ echo '{NO_SYSTEMD}'; exit 0; }}\n"
        f"LC_ALL=C SYSTEMD_COLORS=0 {shlex.join(args)}\n"
    )


def _message(value) -> str:
    if isinstance(value, list):  # journald sends non-UTF-8 messages as a byte array
        try:
            return bytes(v for v in value if isinstance(v, int)).decode("utf-8", "replace")
        except ValueError:
            return ""
    return "" if value is None else str(value)


def parse_journal(stdout: str, stderr: str) -> tuple[list[LogEntry], str] | str:
    """Return (entries, note) or an error text. ``note`` explains limited visibility."""
    if NO_SYSTEMD in stdout:
        return "journalctl was not found on this machine. Logs need systemd's journal."
    entries = []
    for line in stdout.splitlines():
        if not line.startswith("{"):
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            ts = int(rec.get("__REALTIME_TIMESTAMP", 0)) / 1e6
            prio = int(rec.get("PRIORITY", 6))
        except (TypeError, ValueError):
            ts, prio = 0.0, 6
        source = rec.get("_SYSTEMD_UNIT") or rec.get("SYSLOG_IDENTIFIER") or ""
        entries.append(
            LogEntry(ts, prio, str(source), str(rec.get("_PID", "")), _message(rec.get("MESSAGE")))
        )
    note = ""
    err = stderr.strip()
    if "not seeing messages from other users" in err or "users in groups" in err.lower():
        note = (
            "Only your own user's logs are visible. To see system logs, add your user to "
            "the 'adm' or 'systemd-journal' group on that machine."
        )
    elif err and not entries:
        return err[:400]
    return entries, note


# ---- custom commands (MGMT-04) --------------------------------------------------------

MAX_OUTPUT = 200_000  # characters shown; the rest is cut


def custom_script(command: str) -> str:
    if not command.strip():
        raise ValueError("Empty command")
    return command if command.endswith("\n") else command + "\n"


def sudo_argv(argv: list[str]) -> list[str]:
    """Command line for an embedded terminal where the user types the sudo password."""
    return ["sudo", "--", *argv]


def terminal_script(argv_or_command: list[str] | str, *, wait_for_enter: bool = True) -> str:
    """Report the command exit status, optionally pausing before the terminal exits."""
    cmd = argv_or_command if isinstance(argv_or_command, str) else shlex.join(argv_or_command)
    pause = " Press Enter to close." if wait_for_enter else ""
    read = "read _ignored\n" if wait_for_enter else ""
    return (
        # The foreground command still receives Ctrl+C. Keep the reporting shell alive
        # so it can show the exit status after the command restores the terminal screen.
        "trap ':' INT\n"
        # Parse the command separately so explicit exits and syntax errors reach the summary.
        f"sh -c {shlex.quote(cmd)}\n"
        "s=$?\n"
        f"printf '\\n[ssh-panel] Finished with exit status %s.{pause}\\n' \"$s\"\n"
        f"{read}exit $s\n"
    )
