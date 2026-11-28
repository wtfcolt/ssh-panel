"""Collectors turn a machine into Snapshots (FR-MON-01/02/03).

A collector is anything with ``static_info()``, ``collect()`` and ``processes()``
coroutines. A future agent collector (FR-MON-03) implements the same three methods.
Rates (CPU %, network) are computed from the previous sample kept in ``_RateState``.
"""

from __future__ import annotations

import asyncio
import os
import platform
import socket
import time
from pathlib import Path
from typing import Protocol

from ssh_panel.connections.errors import ConnectionFailed
from ssh_panel.connections.ssh import SSHConnection
from ssh_panel.monitoring import parsers as p
from ssh_panel.monitoring.models import DiskUsage, ProcessInfo, Snapshot, StaticInfo
from ssh_panel.monitoring.script import POLL_SCRIPT, PS_COMMAND, STATIC_SCRIPT


class Collector(Protocol):
    async def static_info(self) -> StaticInfo: ...
    async def collect(self) -> Snapshot: ...
    async def processes(self) -> list[ProcessInfo]: ...


class _RateState:
    def __init__(self) -> None:
        self.cpu: dict | None = None
        self.net: dict | None = None
        self.time: float | None = None

    def build(
        self,
        sections: dict[str, str],
        now: float,
        disks: tuple[DiskUsage, ...],
        process_count: int | None,
    ) -> Snapshot:
        missing = tuple(
            name
            for name in ("stat", "meminfo", "loadavg", "uptime", "net/dev", "df")
            if not sections.get(name, "").strip()
        )
        cpu = p.parse_stat(sections.get("stat", ""))
        mem = p.parse_meminfo(sections.get("meminfo", ""))
        load, tasks = p.parse_loadavg(sections.get("loadavg", ""))
        net = p.parse_net_dev(sections.get("net/dev", ""))
        elapsed = now - self.time if self.time is not None else 0.0
        prev_cpu = self.cpu or {}
        rates, rx, tx = p.net_rates(self.net, net, elapsed)
        snapshot = Snapshot(
            timestamp=now,
            cpu_percent=p.cpu_percent(prev_cpu.get("cpu"), cpu.get("cpu")),
            cpu_core_percent=p.core_percents(prev_cpu, cpu) if prev_cpu else (),
            mem_total=mem.get("MemTotal", 0),
            mem_available=mem.get("MemAvailable", 0),
            swap_total=mem.get("SwapTotal", 0),
            swap_free=mem.get("SwapFree", 0),
            load_avg=load,
            uptime_s=p.parse_uptime(sections.get("uptime", "")),
            process_count=process_count if process_count is not None else (tasks or 0),
            disks=disks,
            net=rates,
            net_rx_per_s=rx,
            net_tx_per_s=tx,
            missing=missing,
        )
        self.cpu, self.net, self.time = cpu, net, now
        return snapshot


# ---- local machine: direct reads, no SSH (FR-MON-01) ------------------------------------


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _local_disks(mounts_text: str) -> tuple[DiskUsage, ...]:
    disks = []
    seen = set()
    for device, mount, fstype in p.parse_mounts(mounts_text):
        if device in seen:
            continue
        try:
            st = os.statvfs(mount)
        except OSError:
            continue  # unreadable or stale mount (e.g. a dead network share)
        total = st.f_blocks * st.f_frsize
        if total == 0:
            continue
        free_root = st.f_bfree * st.f_frsize
        avail = st.f_bavail * st.f_frsize
        seen.add(device)
        disks.append(DiskUsage(device, mount, fstype, total, total - free_root, avail))
    return tuple(disks)


class LocalCollector:
    """Reads /proc and statvfs in-process. Called on the worker thread (TD-015)."""

    def __init__(self, proc_root: str = "/proc") -> None:
        self.proc = proc_root
        self._state = _RateState()

    async def static_info(self) -> StaticInfo:
        return await asyncio.to_thread(self._static)

    def _static(self) -> StaticInfo:
        uname = platform.uname()
        return p.parse_static(
            {
                "hostname": socket.gethostname(),
                "os-release": _read("/etc/os-release") or _read("/usr/lib/os-release"),
                "uname": f"{uname.release} {uname.machine}",
                "cpuinfo": _read(f"{self.proc}/cpuinfo"),
            }
        )

    async def collect(self) -> Snapshot:
        # statvfs on a hung network mount can block, so keep it off the event loop.
        return await asyncio.to_thread(self._collect)

    def _collect(self) -> Snapshot:
        sections = {
            name: _read(f"{self.proc}/{name}")
            for name in ("stat", "meminfo", "loadavg", "uptime", "net/dev")
        }
        disks = _local_disks(_read(f"{self.proc}/self/mounts"))
        sections["df"] = "x" if disks else ""
        try:
            procs = sum(1 for e in os.scandir(self.proc) if e.name.isdigit())
        except OSError:
            procs = None
        return self._state.build(sections, time.monotonic(), disks, procs)

    async def processes(self) -> list[ProcessInfo]:
        proc = await asyncio.create_subprocess_exec(
            "ps", "-eo", "pid=,user=,pcpu=,pmem=,rss=,comm=",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            env={**os.environ, "LC_ALL": "C"},
        )  # fmt: skip
        out, _ = await proc.communicate()
        return p.parse_ps(out.decode("utf-8", errors="replace"))


# ---- remote machine over SSH (FR-MON-02) ------------------------------------------------


class SSHCollector:
    def __init__(self, conn: SSHConnection) -> None:
        self.conn = conn
        self._state = _RateState()

    def reset_rates(self) -> None:
        """Call after reconnecting: the old sample is too old to give meaningful rates."""
        self._state = _RateState()

    async def _run_script(self, script: str) -> dict[str, str]:
        result = await self.conn.run("sh -s", input=script)
        if not result.stdout.strip():
            raise ConnectionFailed(
                f"No output from {self.conn.machine.host}: {result.stderr.strip()[:200]}"
            )
        return p.split_sections(result.stdout)

    async def static_info(self) -> StaticInfo:
        return p.parse_static(await self._run_script(STATIC_SCRIPT))

    async def collect(self) -> Snapshot:
        sections = await self._run_script(POLL_SCRIPT)
        try:
            procs = int(sections.get("procs", "").strip())
        except ValueError:
            procs = None
        disks = p.parse_df(sections.get("df", ""))
        return self._state.build(sections, time.monotonic(), disks, procs)

    async def processes(self) -> list[ProcessInfo]:
        result = await self.conn.run(PS_COMMAND)
        return p.parse_ps(result.stdout)


def proc_exists(root: str = "/proc") -> bool:
    return Path(root, "stat").exists()
