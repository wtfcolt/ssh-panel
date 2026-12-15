"""App settings (HIST-03, TERM-04): JSON next to machines.json. Never secrets."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from ssh_panel.config.models import ConfigError


@dataclass
class AppSettings:
    poll_interval_s: float = 2.0  # owner decision 2026-11-28 (Q-04)
    history_raw_hours: float = 24
    history_minute_days: float = 30
    history_quarter_days: float = 365
    external_terminal: str = ""  # e.g. "konsole -e"; empty: auto-detect
    # Saved custom commands (MGMT-04): [{"name": ..., "command": ...}]. Never secrets.
    saved_commands: list[dict] = field(default_factory=list)
    # Alerts (ALRT-01/02; owner-approved defaults 2026-11-28, TD-021)
    alerts_enabled: bool = True
    alert_cpu_pct: float = 90
    alert_cpu_minutes: float = 5
    alert_mem_pct: float = 90
    alert_disk_pct: float = 90
    alert_offline: bool = True
    alert_offline_grace_s: float = 60  # ignore blips shorter than this
    # Window and dashboard (ALRT-07, ALRT-03)
    close_to_tray: bool = True
    card_order: list[str] = field(default_factory=list)  # machine ids
    hidden_cards: list[str] = field(default_factory=list)
    ssh_keepalive: bool = False

    def validate(self) -> None:
        if not 1 <= self.poll_interval_s <= 300:
            raise ConfigError("Poll interval must be between 1 and 300 seconds")
        if not 1 <= self.history_raw_hours <= 24 * 7:
            raise ConfigError("Full-detail history must be between 1 hour and 7 days")
        if not 1 <= self.history_minute_days <= 365:
            raise ConfigError("1-minute history must be between 1 and 365 days")
        if not 1 <= self.history_quarter_days <= 3650:
            raise ConfigError("15-minute history must be between 1 and 3650 days")
        for name in ("alert_cpu_pct", "alert_mem_pct", "alert_disk_pct"):
            if not 1 <= getattr(self, name) <= 100:
                raise ConfigError("Alert thresholds must be between 1 and 100 %")
        if not 0 <= self.alert_cpu_minutes <= 120:
            raise ConfigError("CPU alert duration must be between 0 and 120 minutes")
        if not 0 <= self.alert_offline_grace_s <= 3600:
            raise ConfigError("Offline grace period must be between 0 and 3600 seconds")
        for item in self.saved_commands:
            if (
                not isinstance(item, dict)
                or not str(item.get("name", "")).strip()
                or not str(item.get("command", "")).strip()
            ):
                raise ConfigError("Each saved command needs a name and a command")


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"Cannot read {self.path}: {exc}") from exc
        return settings_from_dict(data)

    def save(self, settings: AppSettings) -> None:
        settings.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".settings.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(asdict(settings), fh, indent=2)
                fh.write("\n")
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def settings_from_dict(data) -> AppSettings:
    """Build validated settings from parsed JSON, ignoring unknown keys."""
    defaults = AppSettings()
    values = {}
    for key, value in (data if isinstance(data, dict) else {}).items():
        if key not in {f.name for f in fields(AppSettings)}:
            continue
        default = getattr(defaults, key)
        if key == "saved_commands" and isinstance(value, list):
            values[key] = [
                {"name": str(v.get("name", "")), "command": str(v.get("command", ""))}
                for v in value
                if isinstance(v, dict)
            ]
        elif isinstance(default, list) and isinstance(value, list):
            values[key] = [str(v) for v in value]
        elif isinstance(default, bool):
            if isinstance(value, bool):
                values[key] = value
        elif isinstance(default, str):
            values[key] = str(value)
        elif isinstance(value, int | float) and not isinstance(value, bool):
            values[key] = float(value)
    settings = AppSettings(**values)
    settings.validate()
    return settings
