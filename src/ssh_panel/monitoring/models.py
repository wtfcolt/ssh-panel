"""Plain data passed from the monitoring worker to the UI (immutable, thread-safe to share)."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field


@dataclass(frozen=True)
class CpuTimes:
    """Cumulative jiffies from one ``cpu`` line of /proc/stat."""

    busy: int
    total: int


@dataclass(frozen=True)
class StaticInfo:
    """Collected once per connection (RES-02)."""

    hostname: str = ""
    os_name: str = ""  # PRETTY_NAME from /etc/os-release
    kernel: str = ""  # uname -r
    arch: str = ""  # uname -m
    cpu_model: str = ""
    cpu_count: int = 0


@dataclass(frozen=True)
class DiskUsage:
    device: str
    mountpoint: str
    fstype: str
    total_bytes: int
    used_bytes: int
    free_bytes: int  # available to unprivileged users, as df reports

    @property
    def percent(self) -> float:
        usable = self.used_bytes + self.free_bytes
        return 100.0 * self.used_bytes / usable if usable else 0.0


@dataclass(frozen=True)
class NetRate:
    interface: str
    rx_bytes_per_s: float
    tx_bytes_per_s: float
    rx_total: int
    tx_total: int


@dataclass(frozen=True)
class Snapshot:
    """One poll of a machine. Rates are None on the first poll (they need two samples)."""

    timestamp: float
    cpu_percent: float | None
    cpu_core_percent: tuple[float, ...]
    mem_total: int  # bytes
    mem_available: int
    swap_total: int
    swap_free: int
    load_avg: tuple[float, float, float]
    uptime_s: float
    process_count: int
    disks: tuple[DiskUsage, ...]
    net: tuple[NetRate, ...]
    net_rx_per_s: float | None
    net_tx_per_s: float | None
    missing: tuple[str, ...] = field(default=())  # sections that could not be read

    @property
    def mem_used(self) -> int:
        return self.mem_total - self.mem_available

    @property
    def mem_percent(self) -> float:
        return 100.0 * self.mem_used / self.mem_total if self.mem_total else 0.0


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    user: str
    cpu_percent: float
    mem_percent: float
    rss_bytes: int
    name: str


class Health(enum.Enum):
    CONNECTING = "connecting"
    ONLINE = "online"
    RECONNECTING = "reconnecting"  # network problem; retrying automatically
    NEEDS_ACTION = "needs_action"  # host key / authentication / passphrase: user must act
    STOPPED = "stopped"


@dataclass(frozen=True)
class MachineStatus:
    health: Health
    message: str = ""
    retry_in_s: float | None = None
    # For NEEDS_ACTION: "host_key_unknown", "host_key_changed", "passphrase", "auth"
    action: str = ""
    fingerprint: str = ""
    key_type: str = ""
