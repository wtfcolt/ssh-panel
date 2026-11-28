"""What the UI knows about each machine. Lives on the GUI thread only."""

from __future__ import annotations

from dataclasses import dataclass, field

from ssh_panel.config.models import Machine
from ssh_panel.monitoring.models import Health, MachineStatus, Snapshot, StaticInfo


@dataclass
class MachineState:
    machine: Machine
    status: MachineStatus = field(default_factory=lambda: MachineStatus(Health.CONNECTING))
    static: StaticInfo | None = None
    snapshot: Snapshot | None = None  # last known values, kept while disconnected
    last_known: dict | None = None  # newest stored sample from a previous run (HIST-04)
    alerts: dict[str, str] = field(default_factory=dict)  # active alert key -> title (ALRT-01)

    @property
    def online(self) -> bool:
        return self.status.health is Health.ONLINE
