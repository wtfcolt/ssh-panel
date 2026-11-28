"""Configuration: machine definitions and app settings. Never holds secrets (FR-SSH-01)."""

from ssh_panel.config.models import ConfigError, Machine, MachineKind
from ssh_panel.config.paths import AppPaths
from ssh_panel.config.store import ConfigStore

__all__ = ["AppPaths", "ConfigError", "ConfigStore", "Machine", "MachineKind"]
