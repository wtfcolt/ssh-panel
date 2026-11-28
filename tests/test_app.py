import json

from PySide6.QtWidgets import QApplication, QLabel, QListWidget

from ssh_panel.app import build_window
from ssh_panel.config import AppPaths
from ssh_panel.ui.theme import COLORS, apply_dark_theme


def _app():
    return QApplication.instance() or QApplication([])


def test_window_starts_dark_with_default_machine(tmp_path):
    app = _app()
    apply_dark_theme(app)
    window = build_window(AppPaths(config_dir=tmp_path, data_dir=tmp_path))
    window.show()
    app.processEvents()
    assert app.style().name().lower() == "fusion"
    assert app.palette().window().color().name() == COLORS["window"]
    items = window.findChild(QListWidget, "machineList")
    assert items.count() == 1
    window.close()


def test_bad_config_is_shown_not_fatal(tmp_path):
    _app()
    (tmp_path / "machines.json").write_text(json.dumps({"machines": [{"name": "x"}]}))
    window = build_window(AppPaths(config_dir=tmp_path, data_dir=tmp_path))
    note = window.findChild(QLabel, "statusNote")
    assert "Configuration problem" in note.text()
    window.close()
