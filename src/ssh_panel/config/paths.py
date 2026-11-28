"""Locations of ssh-panel's files, following the XDG Base Directory convention (TD-018)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_DIR_NAME = "ssh-panel"


def _xdg_dir(env_var: str, default: str) -> Path:
    value = os.environ.get(env_var, "")
    # The XDG spec says relative paths must be ignored.
    if value and os.path.isabs(value):
        return Path(value)
    return Path.home() / default


@dataclass(frozen=True)
class AppPaths:
    config_dir: Path
    data_dir: Path

    @classmethod
    def default(cls) -> AppPaths:
        return cls(
            config_dir=_xdg_dir("XDG_CONFIG_HOME", ".config") / APP_DIR_NAME,
            data_dir=_xdg_dir("XDG_DATA_HOME", ".local/share") / APP_DIR_NAME,
        )

    @property
    def machines_file(self) -> Path:
        return self.config_dir / "machines.json"

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "settings.json"

    @property
    def history_file(self) -> Path:
        return self.data_dir / "history.sqlite3"
