"""Machine definitions (FR-MACH-04, TD-018)."""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class ConfigError(ValueError):
    """A configuration value is invalid or unsafe."""


class MachineKind(StrEnum):
    LOCAL = "local"  # the desktop itself, monitored directly (FR-MON-01)
    SSH = "ssh"  # remote machine over agentless SSH (FR-MON-02)


# Keys that would hold secrets. Refused on load and save (FR-SSH-01).
FORBIDDEN_KEYS = frozenset({"password", "passphrase", "secret", "private_key"})

_HOST_RE = re.compile(r"^[A-Za-z0-9._:%\[\]-]+$")


@dataclass
class Machine:
    """One monitored machine.

    A remote machine is reached either by an ``~/.ssh/config`` alias (``host``
    set to e.g. ``server``) or by explicit fields. Fields left empty fall back to
    ``~/.ssh/config`` and then to SSH defaults; explicit fields override the alias.
    """

    name: str
    kind: MachineKind = MachineKind.SSH
    host: str = ""  # hostname, IP address, or ~/.ssh/config alias
    port: int | None = None  # None: from ~/.ssh/config, else 22
    user: str = ""  # empty: from ~/.ssh/config, else the local user name
    key_path: str = ""  # private key *location* only; empty: agent / config / default keys
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def validate(self) -> None:
        if not self.name.strip():
            raise ConfigError("Machine name must not be empty")
        if not isinstance(self.kind, MachineKind):
            raise ConfigError(f"Unknown machine kind: {self.kind!r}")
        if self.kind is MachineKind.LOCAL:
            return
        if not self.host or not _HOST_RE.match(self.host):
            raise ConfigError(f"Invalid host for machine {self.name!r}: {self.host!r}")
        if self.port is not None and not (1 <= self.port <= 65535):
            raise ConfigError(f"Invalid SSH port for machine {self.name!r}: {self.port}")
        if self.user and not re.match(r"^[A-Za-z0-9._][A-Za-z0-9._-]*\$?$", self.user):
            raise ConfigError(f"Invalid SSH user for machine {self.name!r}: {self.user!r}")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["kind"] = self.kind.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Machine:
        if not isinstance(data, dict):
            raise ConfigError("Machine entry must be an object")
        secret_keys = FORBIDDEN_KEYS.intersection(k.lower() for k in data)
        if secret_keys:
            raise ConfigError(
                f"Machine config must not contain secrets (found: {', '.join(sorted(secret_keys))})"
            )
        known = {"name", "kind", "host", "port", "user", "key_path", "id"}
        unknown = set(data) - known
        if unknown:
            raise ConfigError(f"Unknown machine fields: {', '.join(sorted(unknown))}")
        try:
            kind = MachineKind(data.get("kind", MachineKind.SSH))
        except ValueError as exc:
            raise ConfigError(f"Unknown machine kind: {data.get('kind')!r}") from exc
        port = data.get("port")
        if port is not None and (isinstance(port, bool) or not isinstance(port, int)):
            raise ConfigError(f"SSH port must be a number, got {port!r}")
        machine = cls(
            name=str(data.get("name", "")),
            kind=kind,
            host=str(data.get("host", "")),
            port=port,
            user=str(data.get("user", "")),
            key_path=str(data.get("key_path", "")),
            id=str(data.get("id") or uuid.uuid4().hex),
        )
        machine.validate()
        return machine
