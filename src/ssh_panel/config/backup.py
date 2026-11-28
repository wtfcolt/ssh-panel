"""Export and import machines and settings as one JSON file (ALRT-06, FR-MACH-05).

The file never contains secrets: machine definitions refuse password-like keys, and
settings hold none. Importing validates everything before anything is replaced.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict

from ssh_panel.config.models import ConfigError, Machine
from ssh_panel.config.settings import AppSettings, settings_from_dict
from ssh_panel.config.store import _check_unique

BACKUP_VERSION = 1


def export_text(machines: list[Machine], settings: AppSettings) -> str:
    payload = {
        "ssh_panel_backup": BACKUP_VERSION,
        "exported": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "machines": [m.to_dict() for m in machines],
        "settings": asdict(settings),
    }
    return json.dumps(payload, indent=2) + "\n"


def parse_backup(text: str) -> tuple[list[Machine], AppSettings]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Not a valid backup file: {exc}") from exc
    if not isinstance(data, dict) or data.get("ssh_panel_backup") != BACKUP_VERSION:
        raise ConfigError("Not an ssh-panel backup file (or from an unsupported version)")
    if not isinstance(data.get("machines"), list):
        raise ConfigError("The backup has no machine list")
    machines = [Machine.from_dict(m) for m in data["machines"]]
    for m in machines:
        m.validate()
    _check_unique(machines)
    settings = settings_from_dict(data.get("settings") or {})
    return machines, settings
