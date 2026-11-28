"""Step-by-step connection check for one machine (ALRT-04, NFR-06).

Read-only: looks up the name, opens a TCP connection, logs in with the same rules as
monitoring (key auth, host key verification; never accepts a key), runs a harmless
command and the monitoring script, and checks which management tools exist. Uses its
own short-lived connection so monitoring is not disturbed.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass

from ssh_panel.config.models import Machine, MachineKind
from ssh_panel.connections.errors import HostKeyUnknown, SSHPanelConnectionError
from ssh_panel.connections.hostkeys import HostKeyStore
from ssh_panel.connections.ssh import SSHConnection

OK, WARN, FAIL, SKIP = "ok", "warn", "fail", "skip"
STEP_TIMEOUT = 10.0
TOOLS_SCRIPT = (
    "for t in ps kill df systemctl journalctl sudo; do "
    'command -v "$t" >/dev/null 2>&1 && printf "%s " "$t"; done; echo\n'
    "journalctl -n 1 -q --no-pager >/dev/null 2>&1 && echo journal-ok || echo journal-limited\n"
    "id -nG\n"
)


@dataclass(frozen=True)
class Step:
    name: str
    status: str  # ok, warn, fail, skip
    detail: str
    ms: float | None = None


def _ssh_g(host: str) -> dict[str, str]:
    """What OpenSSH's own config resolves the host to (``ssh -G``; reads config only)."""
    ssh = shutil.which("ssh")
    if not ssh:
        return {}
    import subprocess

    try:
        out = subprocess.run(
            [ssh, "-G", "--", host], capture_output=True, text=True, timeout=5
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    conf: dict[str, str] = {}
    for line in out.splitlines():
        key, _, value = line.partition(" ")
        conf.setdefault(key.lower(), value)
    return conf


def _tools_step(out: str) -> Step:
    lines = out.splitlines() + ["", "", ""]
    tools = lines[0].split()
    missing = [t for t in ("ps", "kill", "systemctl", "journalctl") if t not in tools]
    notes = []
    if missing:
        notes.append(f"missing: {', '.join(missing)} (those features will not work)")
    if lines[1].strip() == "journal-limited":
        notes.append(
            "system logs not readable by this user (add it to the 'adm' or "
            "'systemd-journal' group to see them)"
        )
    detail = f"found: {' '.join(tools) or 'none'}" + (f"; {'; '.join(notes)}" if notes else "")
    return Step("Management tools", WARN if notes else OK, detail)


async def diagnose(
    machine: Machine,
    host_keys: HostKeyStore,
    report: Callable[[Step], None],
    *,
    ssh_config: list[str] | None = None,
) -> list[Step]:
    steps: list[Step] = []

    def add(step: Step) -> None:
        steps.append(step)
        report(step)

    if machine.kind is MachineKind.LOCAL:
        await _diagnose_local(add)
        return steps

    # 1. How the host name is resolved by ssh config
    conf = await asyncio.to_thread(_ssh_g, machine.host)
    hostname = conf.get("hostname", machine.host)
    port = machine.port or int(conf.get("port", "22") or 22)
    user = machine.user or conf.get("user", "")
    if conf:
        add(Step("SSH settings", OK, f"{machine.host} → {user}@{hostname} port {port}"))
    else:
        add(Step("SSH settings", SKIP, "ssh not installed; using the machine's own fields"))

    # 2. Name lookup
    t0 = time.monotonic()
    try:
        infos = await asyncio.wait_for(
            asyncio.get_running_loop().getaddrinfo(hostname, port, type=socket.SOCK_STREAM),
            STEP_TIMEOUT,
        )
    except (OSError, TimeoutError) as exc:
        add(Step("Name lookup", FAIL, f"Cannot resolve {hostname}: {exc}"))
        return steps
    addr = infos[0][4][0]
    add(Step("Name lookup", OK, f"{hostname} is {addr}", (time.monotonic() - t0) * 1000))

    # 3. TCP and SSH banner
    t0 = time.monotonic()
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(addr, port), STEP_TIMEOUT)
        banner = await asyncio.wait_for(reader.readline(), STEP_TIMEOUT)
        writer.close()
    except (OSError, TimeoutError) as exc:
        text = "timed out" if isinstance(exc, TimeoutError) else str(exc)
        add(Step("Network", FAIL, f"Cannot reach {addr} port {port}: {text}"))
        return steps
    ms = (time.monotonic() - t0) * 1000
    server = banner.decode("ascii", "replace").strip() or "no SSH banner"
    status = OK if server.startswith("SSH-") else WARN
    add(Step("Network", status, f"Port {port} open; server says {server}", ms))

    # 4. Login (host key + key authentication, exactly as monitoring does)
    conn = SSHConnection(machine, host_keys, ssh_config=ssh_config)
    t0 = time.monotonic()
    try:
        await conn.connect()
    except HostKeyUnknown as exc:
        add(Step("Host key and login", WARN, f"{exc} Connect from the machine's tab to review it."))
        return steps
    except SSHPanelConnectionError as exc:
        add(Step("Host key and login", FAIL, str(exc)))
        return steps
    add(Step("Host key and login", OK, "Host key verified; key login accepted",
             (time.monotonic() - t0) * 1000))  # fmt: skip
    try:
        # 5. A harmless command
        t0 = time.monotonic()
        try:
            res = await conn.run("echo ssh-panel-ok; uname -sr", timeout=STEP_TIMEOUT)
            ok = "ssh-panel-ok" in res.stdout
            detail = res.stdout.replace("ssh-panel-ok", "").strip() or res.stderr.strip()
            add(Step("Run a command", OK if ok else FAIL, detail, (time.monotonic() - t0) * 1000))
        except SSHPanelConnectionError as exc:
            add(Step("Run a command", FAIL, str(exc)))
            return steps
        # 6. Monitoring data
        from ssh_panel.monitoring.collectors import SSHCollector

        t0 = time.monotonic()
        try:
            snap = await asyncio.wait_for(SSHCollector(conn).collect(), STEP_TIMEOUT)
            ms = (time.monotonic() - t0) * 1000
            if snap.missing:
                add(Step("Monitoring data", WARN, f"Missing: {', '.join(snap.missing)}", ms))
            else:
                add(Step("Monitoring data", OK, f"All sections read; {len(snap.disks)} disks", ms))
        except (SSHPanelConnectionError, TimeoutError, ValueError) as exc:
            add(Step("Monitoring data", FAIL, str(exc) or "timed out"))
        # 7. Management tools
        try:
            res = await conn.run("sh -s", input=TOOLS_SCRIPT, timeout=STEP_TIMEOUT)
            add(_tools_step(res.stdout))
        except SSHPanelConnectionError as exc:
            add(Step("Management tools", FAIL, str(exc)))
    finally:
        await conn.close()
    return steps


async def _diagnose_local(add) -> None:
    from ssh_panel.monitoring.collectors import LocalCollector

    if os.access("/proc/stat", os.R_OK):
        add(Step("System data", OK, "/proc is readable"))
    else:
        add(Step("System data", FAIL, "/proc/stat is not readable"))
        return
    t0 = time.monotonic()
    snap = await LocalCollector().collect()
    ms = (time.monotonic() - t0) * 1000
    status = WARN if snap.missing else OK
    detail = f"Missing: {', '.join(snap.missing)}" if snap.missing else f"{len(snap.disks)} disks"
    add(Step("Monitoring data", status, detail, ms))
    proc = await asyncio.create_subprocess_exec(
        "sh", "-s", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, start_new_session=True,
    )  # fmt: skip
    out, _ = await proc.communicate(TOOLS_SCRIPT.encode())
    add(_tools_step(out.decode("utf-8", "replace")))


def report_text(machine: Machine, steps: list[Step]) -> str:
    marks = {OK: "OK  ", WARN: "WARN", FAIL: "FAIL", SKIP: "SKIP"}
    lines = [f"ssh-panel connection check: {machine.name} ({machine.host or 'local'})"]
    for s in steps:
        ms = f" ({s.ms:.0f} ms)" if s.ms is not None else ""
        lines.append(f"[{marks.get(s.status, s.status)}] {s.name}: {s.detail}{ms}")
    return "\n".join(lines)
