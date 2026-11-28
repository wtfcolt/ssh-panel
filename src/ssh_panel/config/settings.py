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

    def validate(self) -> None:
        if not 1 <= self.poll_interval_s <= 300:
            raise ConfigError("Poll interval must be between 1 and 300 seconds")
        if not 1 <= self.history_raw_hours <= 24 * 7:
            raise ConfigError("Full-detail history must be between 1 hour and 7 days")
        if not 1 <= self.history_minute_days <= 365:
            raise ConfigError("1-minute history must be between 1 and 365 days")
        if not 1 <= self.history_quarter_days <= 3650:
            raise ConfigError("15-minute history must be between 1 and 3650 days")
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
        known = {f.name: f.type for f in fields(AppSettings)}
        values = {}
        for key, value in (data if isinstance(data, dict) else {}).items():
            if key not in known:
                continue
            if key == "external_terminal":
                values[key] = str(value)
            elif key == "saved_commands" and isinstance(value, list):
                values[key] = [
                    {"name": str(v.get("name", "")), "command": str(v.get("command", ""))}
                    for v in value
                    if isinstance(v, dict)
                ]
            elif isinstance(value, int | float) and not isinstance(value, bool):
                values[key] = float(value)
        settings = AppSettings(**values)
        settings.validate()
        return settings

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
