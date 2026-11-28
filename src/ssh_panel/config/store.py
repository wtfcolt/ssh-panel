"""Load and save machine definitions as JSON (FND-03, TD-018)."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from ssh_panel.config.models import ConfigError, Machine, MachineKind

SCHEMA_VERSION = 1


def default_machines() -> list[Machine]:
    """First-run configuration: just the local machine."""
    return [Machine(name="This computer", kind=MachineKind.LOCAL, id="local")]


class ConfigStore:
    def __init__(self, machines_file: Path) -> None:
        self.machines_file = machines_file

    def load_machines(self) -> list[Machine]:
        """Return configured machines; the default set if no file exists yet."""
        if not self.machines_file.exists():
            return default_machines()
        try:
            data = json.loads(self.machines_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"Cannot read {self.machines_file}: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("machines"), list):
            raise ConfigError(f"{self.machines_file}: expected an object with a 'machines' list")
        version = data.get("version", SCHEMA_VERSION)
        if version != SCHEMA_VERSION:
            raise ConfigError(f"{self.machines_file}: unsupported config version {version!r}")
        machines = [Machine.from_dict(entry) for entry in data["machines"]]
        _check_unique(machines)
        return machines

    def save_machines(self, machines: list[Machine]) -> None:
        for machine in machines:
            machine.validate()
        _check_unique(machines)
        payload = {"version": SCHEMA_VERSION, "machines": [m.to_dict() for m in machines]}
        text = json.dumps(payload, indent=2) + "\n"
        directory = self.machines_file.parent
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Write atomically so a crash never leaves a half-written config.
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".machines.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.machines_file)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def _check_unique(machines: list[Machine]) -> None:
    ids = [m.id for m in machines]
    if len(ids) != len(set(ids)):
        raise ConfigError("Machine ids must be unique")
    locals_ = [m for m in machines if m.kind is MachineKind.LOCAL]
    if len(locals_) > 1:
        raise ConfigError("Only one local machine can be configured")
