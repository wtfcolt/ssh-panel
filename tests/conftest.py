import os
from pathlib import Path

import pytest

# Captured before any fixture changes them; used only by the optional real-sshd test.
REAL_HOME = Path.home()
REAL_ENV = dict(os.environ)

# GUI tests run without a display (verified in RES-01).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Keep tests away from the developer's real ~/.ssh, agent and config."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SSH_AUTH_SOCK", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    return home
