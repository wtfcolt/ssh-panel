"""Pure parsing functions: text from /proc, df, ps, os-release -> values (TD-014).

Shared by the local collector (reads the files directly) and the SSH collector
(receives the same text over SSH), so both report identical numbers. Every parser
tolerates missing or odd lines instead of raising, because remote machines vary.
"""

from __future__ import annotations

import contextlib
import re
import shlex

from ssh_panel.monitoring.models import CpuTimes, DiskUsage, NetRate, ProcessInfo, StaticInfo

SECTION_MARK = "@@ssh-panel:"

# Pseudo or uninteresting filesystems hidden from the storage view (FR-MON-08).
PSEUDO_FS = frozenset(
    {
        "tmpfs", "devtmpfs", "devpts", "proc", "sysfs", "cgroup", "cgroup2", "overlay",
        "squashfs", "securityfs", "pstore", "debugfs", "tracefs", "configfs", "fusectl",
        "mqueue", "hugetlbfs", "bpf", "autofs", "binfmt_misc", "efivarfs", "ramfs",
        "rpc_pipefs", "nsfs", "fuse.portal", "fuse.gvfsd-fuse", "selinuxfs", "zram",
    }
)  # fmt: skip


def split_sections(text: str) -> dict[str, str]:
    """Split batched script output on ``@@ssh-panel:<name>`` marker lines.

    Anything before the first marker (for example a login banner) is ignored.
    """
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith(SECTION_MARK):
            current = sections.setdefault(line[len(SECTION_MARK) :].strip(), [])
        elif current is not None:
            current.append(line)
    return {name: "\n".join(lines) for name, lines in sections.items()}


# ---- CPU ------------------------------------------------------------------------------


def parse_stat(text: str) -> dict[str, CpuTimes]:
    """``/proc/stat`` -> {"cpu": total, "cpu0": ..., ...}."""
    result: dict[str, CpuTimes] = {}
    for line in text.splitlines():
        if not line.startswith("cpu"):
            continue
        parts = line.split()
        try:
            values = [int(v) for v in parts[1:]]
        except ValueError:
            continue
        if len(values) < 4:
            continue
        # user nice system idle iowait irq softirq steal guest guest_nice
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        # guest and guest_nice are already included in user and nice.
        total = sum(values[:8])
        result[parts[0]] = CpuTimes(busy=total - idle, total=total)
    return result


def cpu_percent(prev: CpuTimes | None, cur: CpuTimes | None) -> float | None:
    if prev is None or cur is None:
        return None
    dt = cur.total - prev.total
    if dt <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * (cur.busy - prev.busy) / dt))


def core_percents(prev: dict[str, CpuTimes], cur: dict[str, CpuTimes]) -> tuple[float, ...]:
    cores = sorted((k for k in cur if k != "cpu"), key=lambda k: int(k[3:] or 0))
    out = []
    for name in cores:
        value = cpu_percent(prev.get(name), cur[name])
        if value is None:
            return ()
        out.append(value)
    return tuple(out)


# ---- memory, load, uptime ---------------------------------------------------------------


def parse_meminfo(text: str) -> dict[str, int]:
    """``/proc/meminfo`` -> bytes per field."""
    result: dict[str, int] = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if not parts:
            continue
        try:
            value = int(parts[0])
        except ValueError:
            continue
        if len(parts) > 1 and parts[1].lower() == "kb":
            value *= 1024
        result[key.strip()] = value
    if "MemAvailable" not in result and "MemFree" in result:
        # Kernels before 3.14 lack MemAvailable; approximate it.
        result["MemAvailable"] = sum(result.get(k, 0) for k in ("MemFree", "Buffers", "Cached"))
    return result


def parse_loadavg(text: str) -> tuple[tuple[float, float, float], int | None]:
    """``/proc/loadavg`` -> ((1, 5, 15 min), total task count or None)."""
    parts = text.split()
    try:
        load = (float(parts[0]), float(parts[1]), float(parts[2]))
    except (IndexError, ValueError):
        return (0.0, 0.0, 0.0), None
    tasks = None
    if len(parts) > 3 and "/" in parts[3]:
        with contextlib.suppress(ValueError):
            tasks = int(parts[3].split("/")[1])
    return load, tasks


def parse_uptime(text: str) -> float:
    try:
        return float(text.split()[0])
    except (IndexError, ValueError):
        return 0.0


# ---- network ---------------------------------------------------------------------------


def parse_net_dev(text: str) -> dict[str, tuple[int, int]]:
    """``/proc/net/dev`` -> {interface: (rx_bytes, tx_bytes)}, loopback excluded."""
    result: dict[str, tuple[int, int]] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        name, _, rest = line.partition(":")
        name = name.strip()
        fields = rest.split()
        if name == "lo" or len(fields) < 9:
            continue
        try:
            result[name] = (int(fields[0]), int(fields[8]))
        except ValueError:
            continue
    return result


def net_rates(
    prev: dict[str, tuple[int, int]] | None,
    cur: dict[str, tuple[int, int]],
    elapsed: float,
) -> tuple[tuple[NetRate, ...], float | None, float | None]:
    rates = []
    total_rx = total_tx = 0.0
    have_rates = prev is not None and elapsed > 0
    for name in sorted(cur):
        rx, tx = cur[name]
        rx_s = tx_s = 0.0
        if have_rates and name in prev:
            prx, ptx = prev[name]
            # Counters can reset (interface restarted); treat as no traffic.
            rx_s = max(0, rx - prx) / elapsed
            tx_s = max(0, tx - ptx) / elapsed
        total_rx += rx_s
        total_tx += tx_s
        rates.append(NetRate(name, rx_s, tx_s, rx, tx))
    if not have_rates:
        return tuple(rates), None, None
    return tuple(rates), total_rx, total_tx


# ---- storage ---------------------------------------------------------------------------


def _unescape_mount(path: str) -> str:
    # df and /proc/mounts escape spaces and some characters as octal (\040).
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), path)


def parse_df(text: str) -> tuple[DiskUsage, ...]:
    """``df -P -k -T`` output -> real filesystems.

    Also accepts plain ``df -P -k`` (no Type column, for example BusyBox).
    """
    lines = text.splitlines()
    if not lines:
        return ()
    typed = len(lines[0].split()) > 1 and lines[0].split()[1].lower() == "type"
    min_fields = 7 if typed else 6
    disks = []
    seen = set()
    for line in lines[1:]:
        parts = line.split()
        if len(parts) < min_fields:
            continue
        device = parts[0]
        fstype = parts[1] if typed else ""
        nums = parts[2:5] if typed else parts[1:4]
        try:
            total, used, avail = (int(n) for n in nums)
        except ValueError:
            continue
        mount = _unescape_mount(" ".join(parts[min_fields - 1 :]))
        if fstype in PSEUDO_FS or total == 0 or not device.startswith("/"):
            continue
        if device in seen:  # the same device mounted twice (bind mounts, btrfs subvols)
            continue
        seen.add(device)
        disks.append(DiskUsage(device, mount, fstype, total * 1024, used * 1024, avail * 1024))
    return tuple(disks)


def parse_mounts(text: str) -> list[tuple[str, str, str]]:
    """``/proc/mounts`` -> [(device, mountpoint, fstype)] for real filesystems."""
    out = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mount, fstype = parts[0], _unescape_mount(parts[1]), parts[2]
        if fstype in PSEUDO_FS or not device.startswith("/"):
            continue
        out.append((device, mount, fstype))
    return out


# ---- static info -----------------------------------------------------------------------


def parse_os_release(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if not sep or not key.strip() or key.startswith("#"):
            continue
        try:
            parsed = shlex.split(value)
        except ValueError:
            parsed = [value.strip('"')]
        result[key.strip()] = parsed[0] if parsed else ""
    return result


def parse_cpuinfo(text: str) -> tuple[str, int]:
    """``/proc/cpuinfo`` -> (model name, logical CPU count)."""
    model = ""
    count = 0
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key = key.strip().lower()
        if key == "processor":
            count += 1
        elif (
            # x86 uses "model name"; some ARM boards only give "Hardware" or "Model".
            not model
            and key in ("model name", "hardware", "cpu model", "model")
            and value.strip()
            and not value.strip().isdigit()
        ):
            model = value.strip()
    return model, count


def parse_static(sections: dict[str, str]) -> StaticInfo:
    osr = parse_os_release(sections.get("os-release", ""))
    model, count = parse_cpuinfo(sections.get("cpuinfo", ""))
    uname = sections.get("uname", "").split()
    return StaticInfo(
        hostname=sections.get("hostname", "").strip(),
        os_name=osr.get("PRETTY_NAME") or osr.get("NAME", ""),
        kernel=uname[0] if uname else "",
        arch=uname[1] if len(uname) > 1 else "",
        cpu_model=model,
        cpu_count=count,
    )


# ---- processes -------------------------------------------------------------------------


def parse_ps(text: str) -> list[ProcessInfo]:
    """``ps -eo pid=,user=,pcpu=,pmem=,rss=,comm=`` -> processes."""
    out = []
    for line in text.splitlines():
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        try:
            out.append(
                ProcessInfo(
                    pid=int(parts[0]),
                    user=parts[1],
                    cpu_percent=float(parts[2]),
                    mem_percent=float(parts[3]),
                    rss_bytes=int(parts[4]) * 1024,
                    name=parts[5].strip(),
                )
            )
        except ValueError:
            continue
    return out
