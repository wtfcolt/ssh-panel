"""Install script, menu entry and icon (PKG-01/02)."""

import configparser
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import ssh_panel

ROOT = Path(__file__).resolve().parents[1]


def test_scripts_parse_and_never_use_root_or_pip_timeouts():
    for name in ("install.sh", "uninstall.sh"):
        path = ROOT / "scripts" / name
        assert subprocess.run(["sh", "-n", str(path)]).returncode == 0
        text = path.read_text()
        assert "sudo " not in text.replace("sudo apt install", "")  # only as advice
        assert "--timeout" not in text  # slow links must never be cut off


def test_desktop_entry_and_icon():
    entry = configparser.ConfigParser(interpolation=None)
    entry.optionxform = str
    entry.read(ROOT / "packaging" / "ssh-panel.desktop.in")
    e = entry["Desktop Entry"]
    assert e["Exec"] == "@EXEC@" and e["Icon"] == "ssh-panel" and e["Terminal"] == "false"
    assert e["StartupWMClass"] == "ssh-panel" and e["Type"] == "Application"
    main = {"AudioVideo", "Development", "Education", "Game", "Graphics", "Network", "Office",
            "Science", "Settings", "System", "Utility"}  # fmt: skip
    assert len(main & set(e["Categories"].strip(";").split(";"))) == 1  # one menu section
    assert ET.parse(ROOT / "packaging" / "ssh-panel.svg").getroot().tag.endswith("svg")


def test_version_has_one_source():
    text = (ROOT / "pyproject.toml").read_text()
    assert 'dynamic = ["version"]' in text and 'attr = "ssh_panel.__version__"' in text
    assert f"## {ssh_panel.__version__} " in (ROOT / "docs/development/CHANGELOG.md").read_text()
