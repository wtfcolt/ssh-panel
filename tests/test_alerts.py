"""Phase 6: alert rules, tray behaviour, dashboard layout, backup, diagnostics."""

import asyncio
import json
import socket

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from ssh_panel.alerts.engine import AlertEngine, Rules
from ssh_panel.config import Machine, MachineKind
from ssh_panel.config.backup import export_text, parse_backup
from ssh_panel.config.models import ConfigError
from ssh_panel.config.settings import AppSettings, SettingsStore
from ssh_panel.connections.diagnostics import FAIL, OK, WARN, diagnose, report_text
from ssh_panel.monitoring.models import DiskUsage, Health, MachineStatus, Snapshot
from sshserver import known_hosts_line, ssh_server
from test_monitoring import pump, ssh_env, ssh_machine  # noqa: F401

LOCAL = Machine(name="This computer", kind=MachineKind.LOCAL, id="local")
SRV = Machine(name="Server", host="server", id="srv")


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def snap(cpu=10.0, mem_avail=600, disks=(("/", 50),)):
    return Snapshot(
        timestamp=0, cpu_percent=cpu, cpu_core_percent=(), mem_total=1000,
        mem_available=mem_avail, swap_total=0, swap_free=0, load_avg=(0, 0, 0), uptime_s=1,
        process_count=1,
        disks=tuple(DiskUsage("/dev/x", m, "ext4", 100, used, 100 - used) for m, used in disks),
        net=(), net_rx_per_s=0.0, net_tx_per_s=0.0,
    )  # fmt: skip


ONLINE = MachineStatus(Health.ONLINE)
DOWN = MachineStatus(Health.RECONNECTING, "Cannot reach server: No route to host")


# ---- alert engine -----------------------------------------------------------------------


def test_cpu_alert_needs_sustained_load_and_clears_with_hysteresis():
    e = AlertEngine(Rules(cpu_minutes=5))
    assert e.on_snapshot("m", "M", snap(cpu=95), 0) == []
    assert e.on_snapshot("m", "M", snap(cpu=95), 299) == []
    [a] = e.on_snapshot("m", "M", snap(cpu=97), 300)
    assert (a.key, a.severity, a.title) == ("cpu", "warning", "M: CPU usage is high")
    assert "97%" in a.body and "5 minutes" in a.body
    assert e.on_snapshot("m", "M", snap(cpu=99), 400) == []  # notified once
    assert e.on_snapshot("m", "M", snap(cpu=87), 410) == []  # within hysteresis
    [ok] = e.on_snapshot("m", "M", snap(cpu=50), 420)
    assert ok.severity == "ok" and e.active("m") == set()


def test_short_cpu_spike_does_not_alert():
    e = AlertEngine(Rules(cpu_minutes=5))
    e.on_snapshot("m", "M", snap(cpu=99), 0)
    e.on_snapshot("m", "M", snap(cpu=20), 100)  # dropped: timer resets
    assert e.on_snapshot("m", "M", snap(cpu=99), 200) == []
    assert e.on_snapshot("m", "M", snap(cpu=99), 450) == []
    assert [a.key for a in e.on_snapshot("m", "M", snap(cpu=99), 500)] == ["cpu"]


def test_memory_and_each_disk():
    e = AlertEngine()
    out = e.on_snapshot("m", "M", snap(mem_avail=50, disks=(("/", 95), ("/mnt/backup", 40))), 0)
    assert sorted(a.key for a in out) == ["disk:/", "mem"]
    out = e.on_snapshot("m", "M", snap(mem_avail=50, disks=(("/", 95), ("/mnt/backup", 92))), 1)
    assert [a.key for a in out] == ["disk:/mnt/backup"]
    out = e.on_snapshot("m", "M", snap(mem_avail=600, disks=(("/", 50),)), 2)
    assert sorted((a.key, a.severity) for a in out) == [("disk:/", "ok"), ("mem", "ok")]
    assert e.active("m") == set()  # unmounted disk forgotten quietly


def test_offline_alert_after_grace_and_back_online():
    e = AlertEngine(Rules(offline_grace_s=60))
    assert e.on_status("m", "M", DOWN, 0) == []  # was never online: no alert
    e.on_status("m", "M", ONLINE, 10)
    assert e.on_status("m", "M", DOWN, 20) == []
    assert e.tick("m", "M", 70) == []
    [a] = e.tick("m", "M", 81)
    assert a.key == "offline" and "No route to host" in a.body
    assert e.tick("m", "M", 200) == []
    [b] = e.on_status("m", "M", ONLINE, 300)
    assert (b.title, b.severity) == ("M: Back online", "ok")


def test_short_drop_is_not_reported():
    e = AlertEngine(Rules(offline_grace_s=60))
    e.on_status("m", "M", ONLINE, 0)
    e.on_status("m", "M", DOWN, 10)
    assert e.on_status("m", "M", ONLINE, 40) == []
    assert e.tick("m", "M", 500) == []


def test_disabled_rules():
    e = AlertEngine(Rules(enabled=False))
    assert e.on_snapshot("m", "M", snap(cpu=100, mem_avail=0, disks=(("/", 100),)), 1e6) == []
    e.on_status("m", "M", ONLINE, 0)
    e.on_status("m", "M", DOWN, 1)
    assert e.tick("m", "M", 1e6) == []
    e2 = AlertEngine(Rules(offline=False))
    e2.on_status("m", "M", ONLINE, 0)
    e2.on_status("m", "M", DOWN, 1)
    assert e2.tick("m", "M", 1e6) == []


# ---- settings and backup ----------------------------------------------------------------


def test_new_settings_round_trip_and_validation(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    s = AppSettings(
        alert_cpu_pct=80, close_to_tray=False, card_order=["b", "a"], hidden_cards=["c"]
    )
    store.save(s)
    loaded = store.load()
    assert (loaded.alert_cpu_pct, loaded.close_to_tray) == (80, False)
    assert (loaded.card_order, loaded.hidden_cards) == (["b", "a"], ["c"])
    (tmp_path / "s.json").write_text(json.dumps({"close_to_tray": "yes", "alerts_enabled": 0}))
    assert store.load().close_to_tray is True  # wrong types are ignored, not coerced
    with pytest.raises(ConfigError):
        store.save(AppSettings(alert_mem_pct=150))


def test_backup_round_trip_and_refusals():
    settings = AppSettings(poll_interval_s=5, saved_commands=[{"name": "d", "command": "df"}])
    text = export_text([LOCAL, SRV], settings)
    assert "password" not in text.lower() and "passphrase" not in text.lower()
    machines, loaded = parse_backup(text)
    assert [m.id for m in machines] == ["local", "srv"]
    assert loaded.poll_interval_s == 5 and loaded.saved_commands == settings.saved_commands
    data = json.loads(text)
    data["machines"][1]["password"] = "hunter2"
    with pytest.raises(ConfigError):
        parse_backup(json.dumps(data))
    with pytest.raises(ConfigError):
        parse_backup('{"version": 1, "machines": []}')  # a machines.json, not a backup
    with pytest.raises(ConfigError):
        parse_backup("not json")


# ---- window: alerts, tray, layout, import -------------------------------------------------


class FakeTray(QObject):
    show_requested = Signal()
    quit_requested = Signal()
    available = True

    def __init__(self):
        super().__init__()
        self.notes, self.states = [], []

    def notify(self, title, body, warning=True):
        self.notes.append((title, body, warning))

    def set_state(self, problems, tooltip):
        self.states.append((problems, tooltip))

    def hide(self):
        pass


def test_window_alerts_notify_and_show_on_card(qapp):
    from ssh_panel.ui.main_window import MainWindow

    tray = FakeTray()
    w = MainWindow([LOCAL, SRV], tray=tray)
    w._on_snapshot("srv", snap(mem_avail=20))
    assert tray.notes[-1][0] == "Server: Memory is almost full"
    assert w.states["srv"].alerts == {"mem": "Memory is almost full"}
    assert "Memory is almost full" in w.overview.cards["srv"].alerts.text()
    assert tray.states[-1][0] == 1 and "Server" in tray.states[-1][1]
    w._on_snapshot("srv", snap(mem_avail=600))
    assert tray.notes[-1] == ("Server: Memory back to normal", "", False)
    assert w.states["srv"].alerts == {} and tray.states[-1][0] == 0
    w.quit()


def test_close_hides_to_tray_and_quit_closes(qapp):
    from ssh_panel.ui.main_window import MainWindow

    tray = FakeTray()
    w = MainWindow([LOCAL], tray=tray)
    w.show()
    w.close()
    assert not w.isVisible() and not w._quitting
    assert tray.notes[-1][0] == "ssh-panel is still running"
    tray.show_requested.emit()
    assert w.isVisible()
    w.settings = AppSettings(close_to_tray=False)
    w.close()  # with the setting off, closing really closes
    assert not w.isVisible()


def test_overview_reorder_and_hide(qapp):
    from ssh_panel.ui.dashboard import OverviewPage
    from ssh_panel.ui.state import MachineState

    page = OverviewPage()
    changes = []
    page.layout_changed.connect(lambda o, h: changes.append((o, h)))
    tv = Machine(name="TV", host="tvpc", id="tv")
    page.set_machines([MachineState(m) for m in (LOCAL, SRV, tv)])
    assert page.visible_order() == ["local", "srv", "tv"]
    page.cards["tv"].move_requested.emit("tv", -1)
    assert page.visible_order() == ["local", "tv", "srv"]
    page.cards["local"].hide_requested.emit("local")
    assert page.visible_order() == ["tv", "srv"] and page.show_hidden.isVisibleTo(page)
    assert changes[-1] == (["local", "tv", "srv"], ["local"])
    page.show_hidden.click()
    assert page.visible_order() == ["local", "tv", "srv"] and changes[-1][1] == []


def test_import_backup_replaces_machines_and_settings(qapp, tmp_path):
    from ssh_panel.config.store import ConfigStore
    from ssh_panel.ui.main_window import MainWindow

    store = ConfigStore(tmp_path / "machines.json")
    sstore = SettingsStore(tmp_path / "settings.json")
    w = MainWindow([LOCAL], store=store, settings_store=sstore)
    path = tmp_path / "backup.json"
    path.write_text(export_text([LOCAL, SRV], AppSettings(poll_interval_s=7)))
    assert w.import_backup(str(path), ask=False)
    assert set(w.states) == {"local", "srv"} and "srv" in w.views
    assert w.settings.poll_interval_s == 7
    assert [m.id for m in store.load_machines()] == ["local", "srv"]
    out = tmp_path / "again.json"
    w.export_backup(str(out))
    assert [m.id for m in parse_backup(out.read_text())[0]] == ["local", "srv"]
    w.quit()


# ---- diagnostics --------------------------------------------------------------------------


def run(coro):
    return asyncio.run(coro)


def test_diagnose_local():
    steps = run(diagnose(LOCAL, None, lambda s: None))
    assert [s.name for s in steps] == ["System data", "Monitoring data", "Management tools"]
    assert steps[0].status == OK and steps[1].status in (OK, WARN)
    assert "ps" in steps[2].detail


def test_diagnose_ssh_known_unknown_and_closed(ssh_env):  # noqa: F811
    async def main():
        async with ssh_server(ssh_env["tmp"], [ssh_env["key"]]) as server:
            m = ssh_machine(ssh_env, server.port, name="srv")
            # Unknown host: reported, never accepted.
            steps = await diagnose(
                m, ssh_env["store"], lambda s: None, ssh_config=ssh_env["config"]
            )
            assert steps[-1].name == "Host key and login" and steps[-1].status == WARN
            assert ssh_env["kh"].read_text() == ""
            ssh_env["kh"].write_text(known_hosts_line(server.port, server.host_key))
            seen = []
            steps = await diagnose(m, ssh_env["store"], seen.append, ssh_config=ssh_env["config"])
            names = [s.name for s in steps]
            assert names[1:] == ["Name lookup", "Network", "Host key and login", "Run a command",
                                 "Monitoring data", "Management tools"]  # fmt: skip
            assert all(s.status in (OK, WARN, "skip") for s in steps), report_text(m, steps)
            assert seen == steps  # reported live, step by step
            assert "SSH-2.0" in steps[2].detail

    run(main())
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()  # nothing listens here now
    m = ssh_machine(ssh_env, port, name="closed")
    steps = run(diagnose(m, ssh_env["store"], lambda s: None, ssh_config=ssh_env["config"]))
    assert steps[-1].name == "Network" and steps[-1].status == FAIL


def test_diagnostics_dialog_runs(qapp):
    from ssh_panel.ui.diagnostics_dialog import DiagnosticsDialog

    dlg = DiagnosticsDialog(LOCAL, None)
    assert pump(qapp, lambda: dlg.finished_running, timeout=10)
    assert dlg.tree.topLevelItemCount() == 3
    assert "System data" in report_text(LOCAL, dlg.steps)
    dlg.close()
