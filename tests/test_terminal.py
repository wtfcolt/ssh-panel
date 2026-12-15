"""Terminal (Phase 4): command building, embedded sessions, external terminal."""

import os
import time

import pytest
from PySide6.QtWidgets import QApplication

from ssh_panel.config import Machine, MachineKind
from ssh_panel.config.settings import AppSettings, SettingsStore
from ssh_panel.terminal import external
from ssh_panel.terminal.commands import session_command, ssh_args
from ssh_panel.terminal.widget import TerminalSession, terminal_available
from ssh_panel.ui.terminal_page import TerminalPage


def _app():
    return QApplication.instance() or QApplication([])


def pump(app, until, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if until():
            return True
        time.sleep(0.02)
    return False


def test_ssh_args_alias_only():
    assert ssh_args(Machine(name="S", host="server")) == ["--", "server"]


def test_ssh_args_explicit_fields(isolated_home):
    m = Machine(name="T", host="10.0.0.5", port=2222, user="colt", key_path="~/.ssh/tv")
    assert ssh_args(m) == [
        "-p",
        "2222",
        "-l",
        "colt",
        "-i",
        str(isolated_home / ".ssh/tv"),
        "--",
        "10.0.0.5",
    ]


def test_ssh_args_never_add_remote_command_or_sudo():
    args = ssh_args(Machine(name="S", host="server", user="me"))
    assert args[-1] == "server" and "sudo" not in args and "-t" not in args


def test_local_session_uses_login_shell(monkeypatch):
    monkeypatch.setenv("SHELL", "/bin/sh")
    machine = Machine(name="L", kind=MachineKind.LOCAL)
    assert session_command(machine, ssh_keepalive=True) == ("/bin/sh", [])


def test_ssh_keepalive_is_opt_in_and_applies_to_terminal_launches(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    assert not store.load().ssh_keepalive
    store.save(AppSettings(ssh_keepalive=True))
    keepalive = store.load().ssh_keepalive
    assert keepalive

    machine = Machine(name="S", host="server")
    _, default_args = session_command(machine)
    assert default_args == ["--", "server"]
    _, args = session_command(machine, ssh_keepalive=keepalive)
    assert args == [
        "-o", "ServerAliveInterval=30",
        "-o", "IgnoreUnknown=ChannelTimeout",
        "-o", "ChannelTimeout=none",
        "--", "server",
    ]  # fmt: skip
    _, command_args = session_command(machine, "true", ssh_keepalive=keepalive)
    assert command_args == ["-t", *args, "sh -c true"]
    assert external.external_command(machine, "konsole -e", ssh_keepalive=keepalive)[3:] == args


def test_external_command_prefers_setting_then_known_terminals(monkeypatch):
    m = Machine(name="S", host="server")
    assert external.external_command(m, "konsole -e")[:3] == [
        "konsole",
        "-e",
        external.session_command(m)[0],
    ]
    monkeypatch.setattr(
        external.shutil,
        "which",
        lambda exe: "/usr/bin/gnome-terminal" if exe == "gnome-terminal" else None,
    )
    argv = external.external_command(m)
    assert argv[:2] == ["gnome-terminal", "--"] and argv[-2:] == ["--", "server"]
    monkeypatch.setattr(external.shutil, "which", lambda exe: None)
    with pytest.raises(external.NoTerminalFound):
        external.external_command(m)


pytestmark_widget = pytest.mark.skipif(not terminal_available(), reason="QTermWidget missing")


@pytestmark_widget
def test_local_session_runs_commands_and_reconnects(monkeypatch):
    app = _app()
    monkeypatch.setenv("SHELL", "/bin/sh")
    session = TerminalSession(Machine(name="Local", kind=MachineKind.LOCAL, id="local"))
    session.resize(600, 300)
    session.show()
    received = []
    session.term.receivedData.connect(received.append)
    assert session.running
    pump(app, lambda: False, timeout=0.5)
    session.send_text("echo marker-$((6*7))\n")
    assert pump(app, lambda: any("marker-42" in r for r in received))
    session.send_text("exit\n")
    assert pump(app, lambda: not session.running)
    assert not session.reconnect_button.isHidden()
    session.reconnect_button.click()
    assert session.running
    session.close_session()


@pytestmark_widget
def test_terminal_page_tabs_split_and_labels(monkeypatch):
    app = _app()
    monkeypatch.setenv("SHELL", "/bin/sh")
    page = TerminalPage()
    machines = [
        Machine(name="Desk", kind=MachineKind.LOCAL, id="local"),
        Machine(name="Server", host="server", id="srv"),
    ]
    page.set_machines(machines)
    page.show()
    assert page.tabs.isHidden()
    page.open_session(machines[0])
    page.picker.setCurrentIndex(1)
    page.split_current()  # second pane: the picked machine (ssh; may fail to connect here)
    assert page.tabs.count() == 1 and len(page.sessions()) == 2
    assert page.tabs.tabText(0) == "Desk (local) | Server (ssh)"
    page.open_session(machines[0])
    assert page.tabs.count() == 2
    page.close_tab(0)
    assert page.tabs.count() == 1
    page.close_all()
    pump(app, lambda: False, timeout=0.2)
    assert page.tabs.count() == 0 and not page.empty.isHidden()


@pytest.mark.sshd
@pytest.mark.skipif(
    not os.environ.get("SSH_PANEL_TEST_HOST") or not terminal_available(),
    reason="set SSH_PANEL_TEST_HOST to an ~/.ssh/config alias of a real sshd",
)
def test_ssh_terminal_session_real_host(monkeypatch):
    """The embedded terminal runs the user's real ssh (BatchMode-like check: no typing
    of secrets). Read-only: runs `uname -s` on the target and exits."""
    from conftest import REAL_ENV, REAL_HOME

    monkeypatch.setenv("HOME", str(REAL_HOME))
    if REAL_ENV.get("SSH_AUTH_SOCK"):
        monkeypatch.setenv("SSH_AUTH_SOCK", REAL_ENV["SSH_AUTH_SOCK"])
    app = _app()
    session = TerminalSession(Machine(name="real", host=os.environ["SSH_PANEL_TEST_HOST"]))
    session.resize(800, 300)
    session.show()
    received = []
    session.term.receivedData.connect(received.append)
    pump(app, lambda: False, timeout=3)
    session.send_text("uname -s; exit\n")
    assert pump(app, lambda: any("Linux" in r for r in received), timeout=15)
    assert pump(app, lambda: not session.running, timeout=10)
