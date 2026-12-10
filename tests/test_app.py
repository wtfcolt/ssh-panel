import json
import time

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ssh_panel.app import build_window
from ssh_panel.config import AppPaths, ConfigStore, Machine, MachineKind
from ssh_panel.monitoring.models import Health, MachineStatus
from ssh_panel.ui.dialogs import MachineDialog, ManageMachinesDialog
from ssh_panel.ui.theme import COLORS, apply_dark_theme


def _app():
    app = QApplication.instance() or QApplication([])
    apply_dark_theme(app)
    return app


def pump(app, until, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if until():
            return True
        time.sleep(0.02)
    return False


def test_window_shows_live_local_machine(tmp_path):
    app = _app()
    window = build_window(AppPaths(config_dir=tmp_path, data_dir=tmp_path))
    window.service.interval = 0.2
    window.show()
    try:
        assert app.style().name().lower() == "fusion"
        assert app.palette().window().color().name() == COLORS["window"]
        assert window.tabs.count() == 3  # Overview, Terminals, "This computer"
        card = window.overview.cards["local"]
        # Two polls are needed before CPU % exists.
        assert pump(
            app,
            lambda: (
                window.states["local"].snapshot is not None
                and window.states["local"].snapshot.cpu_percent is not None
            ),
        )
        assert "Online" in card.badge.text()
        assert card.cpu.format().endswith("%")
        view = window.views["local"]
        assert view.disks.rowCount() >= 1
        assert view.info_labels["Kernel"].text() != "–"
        # Processes load only when their tab is shown.
        QTest.mouseClick(card.title, Qt.MouseButton.LeftButton)
        assert window.tabs.currentWidget() is view
        view.sections.setCurrentWidget(view.processes)
        assert pump(app, lambda: view.processes.model.rowCount() > 0)
    finally:
        window.close()


def test_bad_config_is_shown_not_fatal(tmp_path):
    _app()
    (tmp_path / "machines.json").write_text(json.dumps({"machines": [{"name": "x"}]}))
    window = build_window(AppPaths(config_dir=tmp_path, data_dir=tmp_path), start_monitoring=False)
    assert "Configuration problem" in window.config_note.text()
    window.close()


def test_needs_action_status_shows_button(tmp_path):
    _app()
    ConfigStore(tmp_path / "machines.json").save_machines([Machine(name="Srv", host="srv", id="s")])
    window = build_window(AppPaths(config_dir=tmp_path, data_dir=tmp_path), start_monitoring=False)
    window._on_status(
        "s",
        MachineStatus(
            Health.NEEDS_ACTION,
            "not known",
            action="host_key_unknown",
            fingerprint="SHA256:abc",
            key_type="ssh-ed25519",
        ),
    )
    card = window.overview.cards["s"]
    assert not card.action.isHidden() and "host key" in card.action.text()
    assert "Needs attention" in card.badge.text()
    window._on_status("s", MachineStatus(Health.RECONNECTING, "refused", retry_in_s=4))
    assert card.action.isHidden() and "retry in 4s" in card.badge.text()
    window.close()


def test_machine_dialog_validates_and_never_has_password_field():
    _app()
    dlg = MachineDialog()
    dlg.host.setText("bad host;")
    dlg._save()
    assert dlg.result() == 0 and "host" in dlg.error.text().lower()
    dlg.host.setText("server")
    dlg._save()
    assert dlg.machine.host == "server" and dlg.machine.name == "server"
    assert dlg.machine.port is None
    assert not any("pass" in name.lower() for name in vars(dlg))


def test_manage_dialog_allows_only_one_local():
    _app()
    dlg = ManageMachinesDialog([Machine(name="Me", kind=MachineKind.LOCAL, id="local")])
    add = MachineDialog(allow_local=not dlg._has_local())
    kinds = [MachineKind(add.kind.itemData(i)) for i in range(add.kind.count())]
    assert kinds == [MachineKind.SSH]


def test_history_tab_charts_recorded_samples(tmp_path):
    app = _app()
    window = build_window(AppPaths(config_dir=tmp_path, data_dir=tmp_path))
    window.service.interval = 0.2
    window.show()
    try:
        view = window.views["local"]
        window.tabs.setCurrentWidget(view)
        view.sections.setCurrentWidget(view.history)
        assert view.history.window_s == 3600
        for seconds in (1800, 900):
            view.history.range.setCurrentIndex(view.history.range.findData(seconds))
            assert view.history.window_s == seconds
        # Live polls are recorded, then the visible History tab charts them.
        assert pump(app, lambda: window.states["local"].snapshot is not None)
        assert pump(
            app,
            lambda: (window.history.flush(), view.history.refresh(), view.history.cpu.has_data())[
                2
            ],
        )
        assert pump(app, lambda: view.history.disk.has_data())
        assert view.history.mem.has_data()
    finally:
        window.close()
    assert any(tmp_path.rglob("history.sqlite3"))
