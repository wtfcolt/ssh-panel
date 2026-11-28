"""Collectors and MonitorService (MON-01, MON-02, MON-05, FR-MON-04)."""

import asyncio
import time

import asyncssh
import pytest
from PySide6.QtCore import QCoreApplication

from ssh_panel.config import Machine, MachineKind
from ssh_panel.connections import Backoff, HostKeyStore, SSHConnection
from ssh_panel.monitoring.collectors import LocalCollector, SSHCollector
from ssh_panel.monitoring.models import Health
from ssh_panel.monitoring.service import MonitorService
from sshserver import known_hosts_line, ssh_server, write_key


def run(coro):
    return asyncio.run(asyncio.wait_for(coro, 30))


def test_local_collector_reads_this_machine():
    async def main():
        c = LocalCollector()
        info = await c.static_info()
        assert info.cpu_count > 0 and info.kernel
        first = await c.collect()
        assert first.cpu_percent is None  # needs two samples
        await asyncio.sleep(0.2)
        second = await c.collect()
        assert second.cpu_percent is not None and 0 <= second.cpu_percent <= 100
        assert second.mem_total > 0 and second.process_count > 0
        assert second.disks and second.missing == ()
        procs = await c.processes()
        assert any(pr.pid == 1 for pr in procs)

    run(main())


@pytest.fixture
def ssh_env(tmp_path):
    key = asyncssh.generate_private_key("ssh-ed25519")
    key_path = write_key(tmp_path / "id_test", key)
    kh = tmp_path / "known_hosts"
    kh.touch()
    cfg = tmp_path / "ssh_config"
    cfg.touch()
    return {
        "tmp": tmp_path,
        "key": key,
        "key_path": key_path,
        "kh": kh,
        "store": HostKeyStore(trusted_files=[kh], write_file=kh),
        "config": [str(cfg)],
    }


def ssh_machine(env, port, **kw):
    return Machine(
        name=kw.pop("name", "remote"),
        host="127.0.0.1",
        port=port,
        user="t",
        key_path=str(env["key_path"]),
        **kw,
    )


def test_ssh_collector_end_to_end(ssh_env):
    """The real poll script, sent over SSH and parsed (runs on this test machine)."""

    async def main():
        async with ssh_server(ssh_env["tmp"], [ssh_env["key"]]) as server:
            ssh_env["kh"].write_text(known_hosts_line(server.port, server.host_key))
            conn = SSHConnection(
                ssh_machine(ssh_env, server.port), ssh_env["store"], ssh_config=ssh_env["config"]
            )
            await conn.connect()
            c = SSHCollector(conn)
            info = await c.static_info()
            assert info.cpu_count > 0 and info.os_name and info.kernel
            await c.collect()
            await asyncio.sleep(0.2)
            snap = await c.collect()
            assert snap.cpu_percent is not None and snap.mem_total > 0
            assert snap.process_count > 0 and snap.missing == ()
            assert snap.net_rx_per_s is not None
            local = await LocalCollector().collect()
            assert snap.mem_total == local.mem_total  # same machine, same parsers
            assert {d.mountpoint for d in snap.disks} == {d.mountpoint for d in local.disks}
            procs = await c.processes()
            assert procs and all(pr.pid > 0 for pr in procs)
            await conn.close()

    run(main())


class Recorder:
    def __init__(self, service):
        self.snapshots, self.statuses, self.statics, self.procs = {}, {}, {}, {}
        service.snapshot.connect(lambda mid, s: self.snapshots.setdefault(mid, []).append(s))
        service.status.connect(lambda mid, s: self.statuses.setdefault(mid, []).append(s))
        service.static_info.connect(lambda mid, s: self.statics.__setitem__(mid, s))
        service.processes.connect(lambda mid, s: self.procs.__setitem__(mid, s))


def pump(app, until, timeout=15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if until():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def qapp():
    return QCoreApplication.instance() or QCoreApplication([])


def test_service_hung_machine_does_not_block_others(qapp, ssh_env):
    """FR-MON-04: a machine that never answers leaves the local machine updating."""
    # A TCP port that accepts but never speaks SSH, served from a helper thread.
    import socket
    import threading

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    held = []
    threading.Thread(target=lambda: held.append(sock.accept()), daemon=True).start()
    port = sock.getsockname()[1]

    service = MonitorService(
        ssh_env["store"],
        interval=0.2,
        ssh_config=ssh_env["config"],
        backoff_factory=lambda: Backoff(initial=0.5, jitter=0),
    )
    rec = Recorder(service)
    local = Machine(name="local", kind=MachineKind.LOCAL, id="local")
    hung = ssh_machine(ssh_env, port, name="hung", id="hung")
    service.start([local, hung])
    try:
        assert pump(qapp, lambda: len(rec.snapshots.get("local", [])) >= 5, timeout=5)
        health = [s.health for s in rec.statuses.get("hung", [])]
        assert Health.CONNECTING in health
        assert not rec.snapshots.get("hung")
        assert rec.statics["local"].cpu_count > 0
        service.request_processes("local")
        assert pump(qapp, lambda: "local" in rec.procs, timeout=5)
        assert isinstance(rec.procs["local"], list) and rec.procs["local"]
    finally:
        service.stop()
        sock.close()


def test_service_unknown_host_then_accept_then_reconnect(qapp, ssh_env):
    """MON-05: needs-action for an unknown key; accepting connects; a drop reconnects."""

    async def serve(stop, info):
        async with ssh_server(ssh_env["tmp"], [ssh_env["key"]]) as server:
            info["server"] = server
            while not stop.is_set():
                await asyncio.sleep(0.05)
                if info.pop("drop", False):
                    server.drop_all()

    import threading

    info, stop_flag = {}, threading.Event()
    t = threading.Thread(target=lambda: asyncio.run(serve(stop_flag, info)), daemon=True)
    t.start()
    assert pump(qapp, lambda: "server" in info, timeout=5)
    server = info["server"]

    service = MonitorService(
        ssh_env["store"],
        interval=0.2,
        ssh_config=ssh_env["config"],
        backoff_factory=lambda: Backoff(initial=0.2, jitter=0),
    )
    rec = Recorder(service)
    machine = ssh_machine(ssh_env, server.port, id="srv")
    service.start([machine])
    try:

        def last():
            return rec.statuses.get("srv", [None])[-1]

        assert pump(qapp, lambda: last() and last().health is Health.NEEDS_ACTION)
        assert last().action == "host_key_unknown"
        assert last().fingerprint == server.host_key.get_fingerprint("sha256")
        assert ssh_env["kh"].read_text() == ""
        service.accept_host_key("srv")
        assert pump(qapp, lambda: len(rec.snapshots.get("srv", [])) >= 2)
        assert rec.statics["srv"].kernel
        assert ssh_env["kh"].read_text().startswith("|1|")
        count = len(rec.snapshots["srv"])
        info["drop"] = True
        assert pump(qapp, lambda: any(s.health is Health.RECONNECTING for s in rec.statuses["srv"]))
        assert pump(qapp, lambda: len(rec.snapshots["srv"]) >= count + 2)
    finally:
        service.stop()
        stop_flag.set()
        t.join(5)


def test_service_set_machines_adds_and_removes(qapp):
    service = MonitorService(interval=0.2)
    rec = Recorder(service)
    service.start([])
    try:
        service.set_machines([Machine(name="local", kind=MachineKind.LOCAL, id="local")])
        assert pump(qapp, lambda: rec.snapshots.get("local"), timeout=5)
        service.set_machines([])
        assert pump(qapp, lambda: rec.statuses["local"][-1].health is Health.STOPPED, timeout=5)
    finally:
        service.stop()
