"""Alert rules evaluated on snapshots the monitor already collects (ALRT-01/02).

Pure logic, no Qt: feed snapshots and statuses with a timestamp, get Alert objects
back. Each condition notifies once when it starts and once when it clears, so a busy
machine does not produce a stream of notifications.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ssh_panel.monitoring.models import Health

HYSTERESIS = 5.0  # percentage points below the threshold before a condition clears


@dataclass(frozen=True)
class Rules:
    enabled: bool = True
    cpu_pct: float = 90
    cpu_minutes: float = 5
    mem_pct: float = 90
    disk_pct: float = 90
    offline: bool = True
    offline_grace_s: float = 60

    @classmethod
    def from_settings(cls, s) -> Rules:
        return cls(
            s.alerts_enabled, s.alert_cpu_pct, s.alert_cpu_minutes, s.alert_mem_pct,
            s.alert_disk_pct, s.alert_offline, s.alert_offline_grace_s,
        )  # fmt: skip


@dataclass(frozen=True)
class Alert:
    machine_id: str
    key: str  # "cpu", "mem", "disk:/", "offline"
    title: str
    body: str
    severity: str  # "warning" or "ok" (cleared)
    timestamp: float


@dataclass
class _MachineState:
    cpu_high_since: float | None = None
    active: set[str] = field(default_factory=set)
    online: bool | None = None
    offline_since: float | None = None
    last_message: str = ""


class AlertEngine:
    def __init__(self, rules: Rules | None = None) -> None:
        self.rules = rules or Rules()
        self._machines: dict[str, _MachineState] = {}

    def set_rules(self, rules: Rules) -> None:
        self.rules = rules

    def forget(self, machine_id: str) -> None:
        self._machines.pop(machine_id, None)

    def active(self, machine_id: str) -> set[str]:
        st = self._machines.get(machine_id)
        return set(st.active) if st else set()

    def _st(self, machine_id: str) -> _MachineState:
        return self._machines.setdefault(machine_id, _MachineState())

    def _raise(self, st, out, machine_id, name, key, title, body, now) -> None:
        if key not in st.active:
            st.active.add(key)
            out.append(Alert(machine_id, key, f"{name}: {title}", body, "warning", now))

    def _clear(self, st, out, machine_id, name, key, title, now) -> None:
        if key in st.active:
            st.active.discard(key)
            out.append(Alert(machine_id, key, f"{name}: {title}", "", "ok", now))

    # ---- inputs -------------------------------------------------------------------------

    def on_snapshot(self, machine_id: str, name: str, snap, now: float) -> list[Alert]:
        r = self.rules
        st = self._st(machine_id)
        out: list[Alert] = []
        if not r.enabled:
            return out
        cpu = snap.cpu_percent
        if cpu is not None:
            if cpu >= r.cpu_pct:
                if st.cpu_high_since is None:
                    st.cpu_high_since = now
                if now - st.cpu_high_since >= r.cpu_minutes * 60:
                    mins = r.cpu_minutes
                    unit = "minute" if mins == 1 else "minutes"
                    body = (
                        f"CPU at {cpu:.0f}% for over {mins:g} {unit} (alert at {r.cpu_pct:.0f}%)."
                    )
                    self._raise(st, out, machine_id, name, "cpu", "CPU usage is high", body, now)
            elif cpu < r.cpu_pct - HYSTERESIS:
                st.cpu_high_since = None
                self._clear(st, out, machine_id, name, "cpu", "CPU usage back to normal", now)
        mem = snap.mem_percent
        if mem is not None:
            if mem >= r.mem_pct:
                body = f"Memory at {mem:.0f}% (alert at {r.mem_pct:.0f}%)."
                self._raise(st, out, machine_id, name, "mem", "Memory is almost full", body, now)
            elif mem < r.mem_pct - HYSTERESIS:
                self._clear(st, out, machine_id, name, "mem", "Memory back to normal", now)
        seen = set()
        for d in snap.disks:
            key = f"disk:{d.mountpoint}"
            seen.add(key)
            if d.percent >= r.disk_pct:
                title = f"Disk {d.mountpoint} is almost full"
                body = f"{d.mountpoint} is {d.percent:.0f}% full (alert at {r.disk_pct:.0f}%)."
                self._raise(st, out, machine_id, name, key, title, body, now)
            elif d.percent < r.disk_pct - HYSTERESIS:
                self._clear(
                    st, out, machine_id, name, key, f"Disk {d.mountpoint} back below limit", now
                )
        for key in [k for k in st.active if k.startswith("disk:") and k not in seen]:
            st.active.discard(key)  # unmounted: forget quietly
        return out

    def on_status(self, machine_id: str, name: str, status, now: float) -> list[Alert]:
        st = self._st(machine_id)
        if status.health is Health.ONLINE:
            st.online, st.offline_since = True, None
            out: list[Alert] = []
            if "offline" in st.active:
                self._clear(st, out, machine_id, name, "offline", "Back online", now)
            return out
        if status.health in (Health.RECONNECTING, Health.NEEDS_ACTION):
            st.last_message = status.message or st.last_message
            if st.online:  # only machines that were online can go offline
                st.online = False
                st.offline_since = now
        elif status.health is Health.STOPPED:
            st.online, st.offline_since = None, None
        return self.tick(machine_id, name, now)

    def tick(self, machine_id: str, name: str, now: float) -> list[Alert]:
        """Call periodically: raises the offline alert once the grace period has passed."""
        st = self._st(machine_id)
        out: list[Alert] = []
        r = self.rules
        if (
            r.enabled and r.offline and st.offline_since is not None
            and now - st.offline_since >= r.offline_grace_s
        ):  # fmt: skip
            body = st.last_message or "The connection was lost."
            self._raise(st, out, machine_id, name, "offline", "Machine is offline", body, now)
        return out
