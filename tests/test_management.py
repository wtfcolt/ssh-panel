"""Management actions (MGMT-01..04, TD-020): scripts, parsers, and real runs."""

import asyncio
import os
import shlex
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, QEvent, QIODevice, QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication

from ssh_panel.config import Machine, MachineKind
from ssh_panel.config.models import ConfigError
from ssh_panel.config.settings import AppSettings, SettingsStore
from ssh_panel.connections import Backoff
from ssh_panel.connections.ssh import CommandResult
from ssh_panel.management import commands as c
from ssh_panel.management.service import ManagementService
from ssh_panel.monitoring.service import MonitorService
from ssh_panel.terminal.commands import session_command
from ssh_panel.terminal.widget import terminal_available
from sshserver import known_hosts_line, ssh_server
from test_monitoring import pump, ssh_env, ssh_machine  # noqa: F401 - fixture reuse

LOCAL = Machine(name="local", kind=MachineKind.LOCAL, id="local")


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


# ---- pure: validation and scripts -------------------------------------------------------


@pytest.mark.parametrize(
    "unit",
    ["ssh.service", "systemd-journald.service", "getty@tty1.service", "dev-x2dmapper.service"],
)
def test_valid_units(unit):
    assert c.valid_unit(unit)


@pytest.mark.parametrize(
    "unit", ["ssh", "x; rm -rf ~.service", "-x.service", "a b.service", "$(id).service", ""]
)
def test_invalid_units_are_refused(unit):
    assert not c.valid_unit(unit)
    with pytest.raises(ValueError):
        c.service_action_script(unit, "restart")


def test_never_signals_init_or_bad_pids():
    for pid in (0, 1, -5, True, "12"):
        with pytest.raises(ValueError):
            c.end_process_script(pid)


def test_scripts_never_add_sudo():
    scripts = [
        c.end_process_script(1234),
        c.end_process_script(1234, force=True),
        c.SERVICES_SCRIPT,
        c.service_action_script("ssh.service", "restart"),
        c.journal_script("ssh.service", 3, 100),
    ]
    assert not any("sudo" in s for s in scripts)
    assert "--no-ask-password" in c.service_action_script("ssh.service", "stop")
    with pytest.raises(ValueError):
        c.service_action_script("ssh.service", "enable")


def test_sudo_argv_only_when_asked():
    assert c.sudo_argv(c.service_argv("ssh.service", "restart")) == [
        "sudo", "--", "systemctl", "restart", "--", "ssh.service",
    ]  # fmt: skip
    assert c.sudo_argv(c.kill_argv(42, force=True)) == ["sudo", "--", "kill", "-KILL", "42"]


# ---- pure: parsers ----------------------------------------------------------------------


def test_parse_end_process_outcomes():
    ok = c.parse_end_process(5, "x", 0, "ended\n", "")
    assert ok.ok and "ended" in ok.message
    alive = c.parse_end_process(5, "x", 0, "still-running\n", "")
    assert not alive.ok and alive.still_running
    denied = c.parse_end_process(5, "x", 1, "", "sh: kill: (5) - Operation not permitted")
    assert not denied.ok and denied.needs_root
    gone = c.parse_end_process(5, "x", 1, "", "kill: (5) - No such process")
    assert gone.ok


SERVICES_OUT = """\
@@ssh-panel:units
ssh.service                 loaded    active   running OpenBSD Secure Shell server
● nginx.service             loaded    failed   failed  A high performance web server
cron.service                loaded    inactive dead    Regular background program processing daemon
auditd.service              not-found inactive dead    auditd.service
@@ssh-panel:files
cron.service                  enabled  enabled
nginx.service                 enabled  enabled
ssh.service                   enabled  enabled
apache2.service               disabled enabled
getty@.service                enabled  enabled
"""


def test_parse_services():
    svcs = {s.unit: s for s in c.parse_services(SERVICES_OUT)}
    assert svcs["ssh.service"].sub == "running" and svcs["ssh.service"].file_state == "enabled"
    assert svcs["nginx.service"].active == "failed"  # the ● marker is stripped
    assert svcs["cron.service"].description.startswith("Regular background")
    assert svcs["apache2.service"].load == "not loaded"  # installed but not loaded
    assert "getty@.service" not in svcs
    assert (
        "auditd.service" not in svcs
    )  # referenced but not installed  # templates are not services you can start
    assert svcs["ssh.service"].name == "ssh"
    assert "systemd was not found" in c.parse_services(c.NO_SYSTEMD + "\n")
    container = "@@ssh-panel:units\nSystem has not been booted with systemd as init system (PID 1). Can't operate.\nFailed to connect to bus: Host is down\n@@ssh-panel:files\nssh.service enabled enabled\n"
    assert "not running" in c.parse_services(container)


def test_parse_service_action():
    done = c.parse_service_action("x.service", "restart", 0, "active\n", "")
    assert done.ok and "now active" in done.message
    polkit = "Failed to restart x.service: Interactive authentication required."
    need = c.parse_service_action("x.service", "restart", 1, polkit, "")
    assert not need.ok and need.needs_root
    other = c.parse_service_action("x.service", "start", 5, "Unit x.service not found.", "")
    assert not other.ok and not other.needs_root


def test_parse_journal():
    lines = [
        '{"__REALTIME_TIMESTAMP":"1700000000000000","PRIORITY":"3","_SYSTEMD_UNIT":"nginx.service","_PID":"12","MESSAGE":"boom"}',
        '{"__REALTIME_TIMESTAMP":"1700000001000000","PRIORITY":"6","SYSLOG_IDENTIFIER":"kernel","MESSAGE":[104,105,255]}',
        '{"__REALTIME_TIMESTAMP":"x","MESSAGE":null}',
        "not json",
    ]
    hint = "Hint: You are currently not seeing messages from other users and the system."
    entries, note = c.parse_journal("\n".join(lines), hint)
    assert [e.message for e in entries][:2] == ["boom", "hi�"]
    assert entries[0].timestamp == 1700000000 and entries[0].priority == 3
    assert entries[0].source == "nginx.service" and entries[1].source == "kernel"
    assert "adm" in note
    assert c.parse_journal("", "Failed to open journal") == "Failed to open journal"
    assert "journalctl was not found" in c.parse_journal(c.NO_SYSTEMD, "")


def test_journal_script_quotes_and_limits():
    script = c.journal_script("ssh.service", 4, 99999)
    assert "-n 5000" in script and "-p 4" in script and "-u ssh.service" in script


# ---- terminal session for a sudo action -------------------------------------------------


def test_terminal_session_for_a_script():
    script = c.terminal_script(c.sudo_argv(c.service_argv("ssh.service", "restart")))
    prog, args = session_command(LOCAL, script)
    assert (prog, args[0]) == ("/bin/sh", "-c") and args[1] == script
    remote = Machine(name="srv", host="server", port=2222, user="me")
    prog, args = session_command(remote, script)
    assert args[:2] == ["-t", "-p"] and args[-2] == "server"
    assert shlex.split(args[-1]) == ["sh", "-c", script]
    # The script runs, reports the exit status, and waits for Enter.
    out = subprocess.run(
        ["/bin/sh", "-c", c.terminal_script("echo hello; exit 3")],
        input="\n", capture_output=True, text=True, timeout=10,
    )  # fmt: skip
    assert out.returncode == 3 and "hello" in out.stdout and "exit status 3" in out.stdout


# ---- settings ---------------------------------------------------------------------------


def test_saved_commands_round_trip(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save(AppSettings(saved_commands=[{"name": "disk", "command": "df -h"}]))
    assert store.load().saved_commands == [{"name": "disk", "command": "df -h"}]
    with pytest.raises(ConfigError):
        store.save(AppSettings(saved_commands=[{"name": "", "command": "x"}]))


# ---- real runs through the service ------------------------------------------------------


def wait_result(qapp, mgmt, request_id, timeout=20):
    got = {}
    mgmt.finished.connect(lambda rid, mid, payload: got.setdefault(rid, payload))
    assert pump(qapp, lambda: request_id in got, timeout=timeout)
    return got[request_id]


@pytest.fixture
def local_service(qapp):
    service = MonitorService(interval=0.5)
    mgmt = ManagementService(service)
    service.start([LOCAL])
    yield service, mgmt
    service.stop()


def test_end_local_process(qapp, local_service):
    _, mgmt = local_service
    child = subprocess.Popen(["sleep", "60"])
    try:
        rid = mgmt.end_process("local", child.pid, "sleep")
        out = wait_result(qapp, mgmt, rid)
        assert out.ok, out.message
        assert child.wait(5) == -15
    finally:
        child.kill()


def test_end_process_that_ignores_term_then_force(qapp, local_service):
    _, mgmt = local_service
    child = subprocess.Popen(["sh", "-c", "trap '' TERM; while :; do sleep 0.1; done"])
    try:
        time.sleep(0.2)
        out = wait_result(qapp, mgmt, mgmt.end_process("local", child.pid, "stubborn"))
        assert out.still_running and not out.ok
        out = wait_result(qapp, mgmt, mgmt.end_process("local", child.pid, "stubborn", True))
        assert out.ok, out.message
        assert child.wait(5) == -9
    finally:
        child.kill()


@pytest.mark.skipif(os.geteuid() == 0, reason="root may signal every process")
def test_end_someone_elses_process_offers_sudo(qapp, local_service):
    _, mgmt = local_service
    out = wait_result(qapp, mgmt, mgmt.end_process("local", 2, "kthreadd"))
    assert not out.ok


def test_custom_command_local(qapp, local_service):
    _, mgmt = local_service
    res = wait_result(qapp, mgmt, mgmt.run_custom("local", "echo out; echo err >&2; exit 3"))
    assert (res.exit_status, res.stdout, res.stderr) == (3, "out\n", "err\n")


def assert_streams_before_exit(qapp, mgmt, machine_id, gate):
    output, results = [], []
    mgmt.output.connect(lambda *args: output.append(args))
    mgmt.finished.connect(lambda *args: results.append(args))
    request = mgmt.run_custom(
        machine_id,
        f"printf before; while [ ! -f {shlex.quote(str(gate))} ]; do sleep 0.05; done; "
        "printf after >&2; exit 3",
        stream=True,
    )
    try:
        assert pump(qapp, lambda: output)
        assert output == [(request, machine_id, "before")]
        assert not results
    finally:
        gate.touch()
    assert pump(qapp, lambda: results)
    assert output[-1] == (request, machine_id, "after")
    assert results == [(request, machine_id, CommandResult(3, "", ""))]


def test_custom_command_streams_locally(qapp, local_service, tmp_path):
    _, mgmt = local_service
    assert_streams_before_exit(qapp, mgmt, "local", tmp_path / "local-gate")


def test_sudo_is_never_prompted_outside_a_terminal(qapp, local_service):
    """A custom command that uses sudo cannot sit waiting for a hidden password prompt."""
    _, mgmt = local_service
    res = wait_result(qapp, mgmt, mgmt.run_custom("local", "tty || echo no-tty"))
    assert "no-tty" in res.stdout


def test_unknown_or_offline_machine(qapp, local_service):
    _, mgmt = local_service
    assert wait_result(qapp, mgmt, mgmt.run_custom("nope", "true")) == "Unknown machine"
    stopped = MonitorService()
    m2 = ManagementService(stopped)
    assert wait_result(qapp, m2, m2.run_custom("local", "true")) == "Monitoring is not running"


@pytest.fixture
def remote_service(qapp, ssh_env, tmp_path):  # noqa: F811
    remote = tmp_path / "sftp"
    remote.mkdir()

    async def serve(stop, info):
        async with ssh_server(ssh_env["tmp"], [ssh_env["key"]], sftp_root=remote) as server:
            info["server"] = server
            while not stop.is_set():
                await asyncio.sleep(0.05)

    info, stop_flag = {}, threading.Event()
    t = threading.Thread(target=lambda: asyncio.run(serve(stop_flag, info)), daemon=True)
    t.start()
    assert pump(qapp, lambda: "server" in info, timeout=5)
    server = info["server"]
    ssh_env["kh"].write_text(known_hosts_line(server.port, server.host_key))
    service = MonitorService(
        ssh_env["store"], interval=0.3, ssh_config=ssh_env["config"],
        backoff_factory=lambda: Backoff(initial=0.2, jitter=0),
    )  # fmt: skip
    mgmt = ManagementService(service)
    snaps = []
    service.snapshot.connect(lambda mid, s: snaps.append(s))
    service.start([ssh_machine(ssh_env, server.port, id="srv")])
    try:
        assert pump(qapp, lambda: len(snaps) >= 1)
        yield service, mgmt, snaps, remote
    finally:
        service.stop()
        stop_flag.set()
        t.join(5)


def test_custom_command_over_ssh(qapp, remote_service, tmp_path):
    _, mgmt, snaps, _ = remote_service
    res = wait_result(qapp, mgmt, mgmt.run_custom("srv", "echo over-ssh; exit 4"))
    assert (res.exit_status, res.stdout) == (4, "over-ssh\n")
    assert_streams_before_exit(qapp, mgmt, "srv", tmp_path / "ssh-gate")
    child = subprocess.Popen(["sleep", "60"])
    try:
        out = wait_result(qapp, mgmt, mgmt.end_process("srv", child.pid, "sleep"))
        assert out.ok, out.message
        assert child.wait(5) == -15
    finally:
        child.kill()
    n = len(snaps)
    assert pump(qapp, lambda: len(snaps) >= n + 2)


def test_sftp_files_tab_round_trip(qapp, remote_service, isolated_home):
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDropEvent

    from ssh_panel.ui.files_view import FilesView

    service, _, _, remote = remote_service
    (remote / "data").mkdir()
    (isolated_home / "out").mkdir()
    contents = bytes(range(256)) * 4096
    first = isolated_home / "example file.bin"
    first.write_bytes(contents)
    second = isolated_home / "second.bin"
    second.write_bytes(b"second")

    view = FilesView("srv", service)
    view.set_online(True)
    view.resize(900, 600)
    view.show()
    try:
        assert pump(qapp, lambda: view.remote_tree.topLevelItemCount() == 1)
        assert view.local_directory == isolated_home

        remote_folder = view.remote_tree.topLevelItem(0)
        view.remote_tree.itemDoubleClicked.emit(remote_folder, 0)
        assert pump(qapp, lambda: view.remote_directory == "/data")
        view.remote_up.click()
        assert pump(qapp, lambda: view.remote_directory == "/")

        view.queue.pause_button.click()
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in (first, second)])
        destination = view.remote_tree.visualItemRect(view.remote_tree.topLevelItem(0)).center()
        upload_enter = QDragEnterEvent(
            destination, Qt.DropAction.CopyAction, mime,
            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        qapp.sendEvent(view.remote_tree.viewport(), upload_enter)
        assert upload_enter.isAccepted()
        upload = QDropEvent(
            QPointF(destination), Qt.DropAction.CopyAction, mime,
            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        qapp.sendEvent(view.remote_tree.viewport(), upload)
        assert upload.isAccepted()
        queue = view.queue.tree
        assert queue.topLevelItemCount() == 2
        assert all(queue.topLevelItem(i).text(3) == "Queued" for i in range(2))
        assert not list((remote / "data").iterdir())
        view.queue.pause_button.click()
        assert queue.topLevelItem(0).text(3) == "Transferring…"
        assert queue.topLevelItem(1).text(3) == "Queued"
        assert pump(qapp, lambda: queue.topLevelItem(1).text(3) == "Completed")
        assert queue.topLevelItem(0).text(3) == "Completed"
        assert (remote / "data" / first.name).read_bytes() == contents
        assert (remote / "data" / second.name).read_bytes() == b"second"

        assert pump(qapp, lambda: view._remote_ready)
        view.remote_tree.itemDoubleClicked.emit(view.remote_tree.topLevelItem(0), 0)
        assert pump(qapp, lambda: view.remote_tree.topLevelItemCount() == 2)
        remote_file = view.remote_tree.topLevelItem(0)
        view.remote_tree.setCurrentItem(remote_file)
        assert pump(qapp, lambda: view.local_model.index(str(isolated_home / "out")).isValid())
        folder = view.local_model.index(str(isolated_home / "out"))
        local_drop_point = view.local_tree.visualRect(folder).center()

        class RemoteDrop(QDropEvent):
            def source(self):
                return view.remote_tree

        class RemoteEnter(QDragEnterEvent):
            def source(self):
                return view.remote_tree

        remote_mime = view.remote_tree.file_mime_data()
        download_enter = RemoteEnter(
            local_drop_point, Qt.DropAction.CopyAction, remote_mime,
            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        qapp.sendEvent(view.local_tree.viewport(), download_enter)
        assert download_enter.isAccepted()
        download = RemoteDrop(
            QPointF(local_drop_point), Qt.DropAction.CopyAction, remote_mime,
            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
        )
        qapp.sendEvent(view.local_tree.viewport(), download)
        assert download.isAccepted()
        target = isolated_home / "out" / first.name
        assert pump(qapp, lambda: queue.topLevelItem(2).text(3) == "Completed")
        assert target.read_bytes() == contents

        view.local_tree.doubleClicked.emit(folder)
        assert view.local_directory == target.parent
        view.remote_tree.itemDoubleClicked.emit(remote_file, 0)
        assert pump(qapp, lambda: "already exists" in queue.topLevelItem(3).text(3))
        assert target.read_bytes() == contents

        view.remote_tree.itemDoubleClicked.emit(view.remote_tree.topLevelItem(1), 0)
        assert pump(qapp, lambda: queue.topLevelItem(4).text(3) == "Completed")
        assert (target.parent / second.name).read_bytes() == b"second"
        view.local_up.click()
        assert view.local_directory == isolated_home

        # A local file double-click copies to the directory currently open on the right.
        third = isolated_home / "third"
        third.write_bytes(b"third")
        assert pump(qapp, lambda: view.local_model.index(str(third)).isValid())
        view.local_tree.doubleClicked.emit(view.local_model.index(str(third)))
        assert pump(qapp, lambda: queue.topLevelItem(5).text(3) == "Completed")
        assert (remote / "data" / third.name).read_bytes() == b"third"

        view.queue.clear_button.click()
        assert queue.topLevelItemCount() == 0

        assert pump(qapp, lambda: view._remote_ready)
        fourth = isolated_home / "fourth"
        fourth.touch()
        assert pump(qapp, lambda: view.local_model.index(str(fourth)).isValid())
        view.queue.pause_button.click()
        view.local_tree.doubleClicked.emit(view.local_model.index(str(fourth)))
        queue.setCurrentItem(queue.topLevelItem(0))
        view.queue.remove_button.click()
        assert queue.topLevelItemCount() == 0
        view.queue.pause_button.click()
        assert not (remote / "data" / fourth.name).exists()
    finally:
        view.close()


# ---- UI with a fake transport -----------------------------------------------------------


class FakeMonitor(QObject):
    command_done = Signal(int, str, object)
    command_output = Signal(int, str, str)

    def __init__(self, replies):
        super().__init__()
        self.replies = replies  # list of (match substring, CommandResult)
        self.scripts = []
        self.n = 0

    def run_script(self, machine_id, script, timeout=30.0, *, output_limit=0):
        self.n += 1
        rid = self.n
        self.scripts.append(script)
        result = next((r for key, r in self.replies if key in script), "no reply")

        def reply():
            if output_limit and isinstance(result, CommandResult):
                self.command_output.emit(rid, machine_id, result.stdout + result.stderr)
                self.command_done.emit(rid, machine_id, CommandResult(result.exit_status, "", ""))
            else:
                self.command_done.emit(rid, machine_id, result)

        QTimer.singleShot(0, reply)
        return rid


def test_machine_view_management_sections(qapp, monkeypatch):
    from ssh_panel.ui import machine_view, management_view
    from ssh_panel.ui.machine_view import MachineView
    from ssh_panel.ui.state import MachineState

    journal = '{"__REALTIME_TIMESTAMP":"1700000000000000","PRIORITY":"3","_SYSTEMD_UNIT":"nginx.service","MESSAGE":"boom"}\n'
    fake = FakeMonitor([
        ("list-units", CommandResult(0, SERVICES_OUT, "")),
        ("systemctl --no-ask-password restart", CommandResult(
            1, "Failed to restart nginx.service: Interactive authentication required.\n", "")),
        ("journalctl", CommandResult(0, journal, "")),
        ("kill -TERM 4242", CommandResult(1, "", "kill: (4242) - Operation not permitted")),
    ])  # fmt: skip
    for mod in (machine_view, management_view):
        monkeypatch.setattr(mod, "confirm", lambda *a, **k: True)
        monkeypatch.setattr(mod, "offer_sudo", lambda *a, **k: True)
    view = MachineView(MachineState(LOCAL), management=ManagementService(fake))
    terminals = []
    view.terminal_script_requested.connect(lambda *a: terminals.append(a))
    view.show()

    view.sections.setCurrentWidget(view.services)
    assert pump(qapp, lambda: view.services.loaded, timeout=3)
    assert view.services.proxy.rowCount() == 4
    view.services.state_filter.setCurrentIndex(2)  # Failed only
    assert view.services.proxy.rowCount() == 1
    view.services.view.selectRow(0)
    assert view.services.selected().unit == "nginx.service"
    assert view.services.buttons["start"].isEnabled()
    assert not view.services.buttons["stop"].isEnabled()
    view.services._act("restart")
    assert pump(qapp, lambda: terminals, timeout=3)
    mid, script, title = terminals[-1]
    assert "sudo -- systemctl restart -- nginx.service" in script and "sudo" in title

    view.services._show_logs()
    assert view.sections.currentWidget() is view.logs
    assert pump(qapp, lambda: view.logs.loaded, timeout=3)
    assert view.logs.model.item(0, 3).text() == "boom"
    assert "-u nginx.service" in fake.scripts[-1]

    view.end_process(4242, "victim")
    assert pump(qapp, lambda: len(terminals) == 2, timeout=3)
    assert "sudo -- kill -TERM 4242" in terminals[-1][1]

    assert not any("sudo" in s for s in fake.scripts)  # the app itself never runs sudo
    view.close()


@pytest.mark.skipif(not terminal_available(), reason="QTermWidget missing")
def test_command_tabs_run_independently_and_keep_output(qapp, monkeypatch):
    from ssh_panel.ui import management_view
    from ssh_panel.ui.main_window import MainWindow

    decisions = iter((False, True, True, True))
    monkeypatch.setattr(management_view, "confirm", lambda *a: next(decisions))
    saved = [{"name": "Saved task", "command": "printf 'saved-output\\n'; exit 3"}]
    window = MainWindow([LOCAL], settings=AppSettings(saved_commands=saved))
    window.show()
    window.open_machine(LOCAL.id)
    view = window.views[LOCAL.id]
    commands = view.commands
    view.sections.setCurrentWidget(commands)
    try:
        interactive = (
            "test -t 0 && test -t 1 && printf 'pty-ready\\n'; "
            "read -r value; printf 'response: %s\\n' \"$value\" >&2"
        )
        commands.command.setPlainText(interactive)
        commands.run_button.click()
        assert commands.tabs.count() == 0

        commands.run_button.click()
        first = commands.tabs.currentWidget()
        first_output = []
        first.term.receivedData.connect(first_output.append)
        assert pump(qapp, lambda: "pty-ready" in "".join(first_output), timeout=5)
        assert first.running

        commands.saved_list.setCurrentRow(0)
        commands.saved_list.itemDoubleClicked.emit(commands.saved_list.item(0))
        second = commands.tabs.currentWidget()
        second_output = []
        second.term.receivedData.connect(second_output.append)
        assert second is not first and commands.tabs.count() == 2
        assert commands.tabs.tabText(1) == "Saved task"
        assert window.tabs.currentWidget() is view and window.terminals.tabs.count() == 0
        assert pump(qapp, lambda: not second.running, timeout=5)
        assert "saved-output" in "".join(second_output)
        assert "exit status 3" in "".join(second_output)
        assert second.stack.currentWidget() is second.term
        assert first.running

        commands.tabs.setCurrentWidget(first)
        first.send_text("hello\n")
        assert pump(qapp, lambda: not first.running, timeout=5)
        assert "response: hello" in "".join(first_output)
        assert "exit status 0" in "".join(first_output)
        assert first.stack.currentWidget() is first.term

        commands.command.setPlainText("printf '%s\\n' \"$$\"; read -r value")
        commands.run_button.click()
        third = commands.tabs.currentWidget()
        third_output = []
        third.term.receivedData.connect(third_output.append)
        assert pump(qapp, lambda: "\n" in "".join(third_output), timeout=5)
        shell_pid = third.term.getShellPID()
        command_pid = int("".join(third_output).strip())
        commands.tabs.tabCloseRequested.emit(commands.tabs.indexOf(third))
        assert commands.tabs.count() == 2
        qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert pump(qapp, lambda: not os.path.exists(f"/proc/{shell_pid}"), timeout=5)

        # A container's init can leave an already-exited orphan unreaped.
        def command_exited():
            try:
                state = Path(f"/proc/{command_pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
            except FileNotFoundError:
                return True
            return state == "Z"

        assert pump(qapp, command_exited, timeout=5)
    finally:
        window.close()
    assert commands.tabs.count() == 0 and not commands.empty.isHidden()


@pytest.mark.skipif(not terminal_available(), reason="QTermWidget missing")
def test_stopping_a_command_monitor_keeps_terminal_and_output(qapp, monkeypatch):
    from ssh_panel.ui import management_view

    monkeypatch.setattr(management_view, "confirm", lambda *a: True)
    view = management_view.CommandsView(LOCAL)
    view.resize(900, 500)
    view.show()
    try:
        view.command.setPlainText("while :; do printf 'monitor tick\\n'; sleep 0.1; done")
        view.run_button.click()
        session = view.tabs.currentWidget()
        output = []
        session.term.receivedData.connect(output.append)
        assert pump(qapp, lambda: "".join(output).count("monitor tick") >= 2, timeout=5)
        assert session.running and session.term.isVisible()

        session.send_text("\x03")  # Ctrl+C
        assert pump(qapp, lambda: not session.running, timeout=5)
        assert view.tabs.currentWidget() is session
        assert session.term.isVisible()
        history = QBuffer()
        assert history.open(QIODevice.OpenModeFlag.WriteOnly)
        session.term.saveHistory(history)
        retained_output = bytes(history.data())
        assert b"monitor tick" in retained_output
        assert b"Finished with exit status 130" in retained_output
    finally:
        view.close_all()
        view.close()
        qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.mark.skipif(
    not terminal_available() or not shutil.which("ssh"), reason="Requires a terminal and ssh"
)
def test_command_tab_runs_over_system_ssh(qapp, monkeypatch, ssh_env, tmp_path):  # noqa: F811
    from ssh_panel.ui import management_view
    from ssh_panel.ui.main_window import MainWindow

    ssh = tmp_path / "ssh"
    known_hosts = f"UserKnownHostsFile={ssh_env['kh']}"
    ssh.write_text(
        f"#!/bin/sh\nexec {shlex.quote(shutil.which('ssh'))} -F /dev/null "
        f'-o BatchMode=yes -o StrictHostKeyChecking=yes -o {shlex.quote(known_hosts)} "$@"\n'
    )
    ssh.chmod(0o700)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(management_view, "confirm", lambda *a: True)

    async def run():
        async with ssh_server(ssh_env["tmp"], [ssh_env["key"]]) as server:
            ssh_env["kh"].write_text(known_hosts_line(server.port, server.host_key))
            machine = ssh_machine(ssh_env, server.port)
            window = MainWindow([machine], settings=AppSettings(ssh_keepalive=True))
            window.show()
            window.open_machine(machine.id)
            machine_view = window.views[machine.id]
            view = machine_view.commands
            machine_view.sections.setCurrentWidget(view)
            try:
                view.command.setPlainText("printf 'remote-output\\n'; exit 4")
                view.run_button.click()
                session = view.tabs.currentWidget()
                assert session.ssh_keepalive
                output = []
                session.term.receivedData.connect(output.append)
                while session.running:
                    qapp.processEvents()
                    await asyncio.sleep(0.02)
                assert server.connections
                assert "remote-output" in "".join(output)
                assert "exit status 4" in "".join(output)
                assert session.stack.currentWidget() is session.term
            finally:
                window.close()
                qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    asyncio.run(asyncio.wait_for(run(), timeout=10))


# ---- optional: read-only checks against a real machine -----------------------------------


@pytest.mark.sshd
@pytest.mark.skipif(
    not os.environ.get("SSH_PANEL_TEST_HOST"),
    reason="set SSH_PANEL_TEST_HOST to an ~/.ssh/config alias of a real sshd",
)
def test_real_sshd_services_logs_and_diagnostics(monkeypatch, tmp_path):
    """Read-only: lists services, reads recent logs, runs the connection check. Starts,
    stops, or kills nothing. SSH_PANEL_TEST_HOST=server pytest -m sshd -s"""
    from conftest import REAL_ENV, REAL_HOME
    from ssh_panel.connections import HostKeyStore, SSHConnection
    from ssh_panel.connections.diagnostics import FAIL, diagnose, report_text

    monkeypatch.setenv("HOME", str(REAL_HOME))
    if REAL_ENV.get("SSH_AUTH_SOCK"):
        monkeypatch.setenv("SSH_AUTH_SOCK", REAL_ENV["SSH_AUTH_SOCK"])
    store = HostKeyStore(write_file=tmp_path / "known_hosts")  # never writes to ~/.ssh
    host = os.environ["SSH_PANEL_TEST_HOST"]
    machine = Machine(name="real", host=host)

    async def main():
        conn = SSHConnection(machine, store)
        await conn.connect()
        try:
            res = await conn.run("sh -s", input=c.SERVICES_SCRIPT)
            services = c.parse_services(res.stdout)
            assert isinstance(services, list) and services, res.stdout[:500]
            running = [s for s in services if s.sub == "running"]
            assert running and all(c.valid_unit(s.unit) for s in services)
            res = await conn.run("sh -s", input=c.journal_script(None, None, 20))
            logs = c.parse_journal(res.stdout, res.stderr)
            assert not isinstance(logs, str), logs
            entries, note = logs
            res = await conn.run("sh -s", input=c.journal_script(running[0].unit, 3, 5))
            assert not isinstance(c.parse_journal(res.stdout, res.stderr), str)
            print(
                f"\n{host}: {len(services)} services, {len(running)} running, "
                f"{sum(s.active == 'failed' for s in services)} failed; "
                f"{len(entries)} log entries{'; ' + note if note else ''}"
            )
        finally:
            await conn.close()
        steps = await diagnose(machine, store, lambda s: None)
        print(report_text(machine, steps))
        assert not any(s.status == FAIL for s in steps)

    asyncio.run(main())
