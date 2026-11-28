"""Connection core (FND-05) against an in-process SSH server."""

import asyncio
import os
import shutil
import subprocess

import asyncssh
import pytest

from ssh_panel.config import Machine
from ssh_panel.connections import (
    AuthenticationFailed,
    Backoff,
    ConnectionFailed,
    ConnectionState,
    HostKeyChanged,
    HostKeyStore,
    HostKeyUnknown,
    PassphraseRequired,
    SSHConnection,
    keep_connected,
)
from sshserver import known_hosts_line, ssh_server, write_key


def run(coro):
    return asyncio.run(asyncio.wait_for(coro, 30))


@pytest.fixture
def client_key():
    return asyncssh.generate_private_key("ssh-ed25519")


@pytest.fixture
def env(tmp_path, client_key):
    """Key file, an OpenSSH-style known_hosts, ssh-panel's own known_hosts, an ssh config."""
    key_path = write_key(tmp_path / "id_test", client_key)
    openssh_kh = tmp_path / "openssh_known_hosts"
    openssh_kh.touch()
    store = HostKeyStore(trusted_files=[openssh_kh], write_file=openssh_kh)
    empty_config = tmp_path / "ssh_config"
    empty_config.touch()
    return {
        "tmp": tmp_path,
        "key": key_path,
        "openssh_kh": openssh_kh,
        "store": store,
        "config": [str(empty_config)],
    }


def make_conn(env, port, **machine_fields):
    fields = {
        "name": "test",
        "host": "127.0.0.1",
        "port": port,
        "user": "tester",
        "key_path": str(env["key"]),
    }
    fields.update(machine_fields)
    return SSHConnection(
        Machine(**fields), env["store"], connect_timeout=5, ssh_config=env["config"]
    )


def trust(env, server):
    env["openssh_kh"].write_text(known_hosts_line(server.port, server.host_key))


def test_connect_and_run_command(env, client_key):
    async def main():
        async with ssh_server(env["tmp"], [client_key]) as server:
            trust(env, server)
            conn = make_conn(env, server.port)
            await conn.connect()
            assert conn.state is ConnectionState.CONNECTED
            result = await conn.run("echo hello")
            assert (result.exit_status, result.stdout) == (0, "hello\n")
            piped = await conn.run("cat", input="line1\nline2\n")
            assert piped.stdout == "line1\nline2\n"
            assert (await conn.run("exit 3")).exit_status == 3
            await conn.close()
            assert conn.state is ConnectionState.DISCONNECTED

    run(main())


def test_unknown_host_is_refused_then_accepted(env, client_key):
    async def main():
        async with ssh_server(env["tmp"], [client_key]) as server:
            conn = make_conn(env, server.port)
            with pytest.raises(HostKeyUnknown) as info:
                await conn.connect()
            err = info.value
            assert not err.retryable
            assert err.fingerprint == server.host_key.get_fingerprint("sha256")
            assert err.key_type == "ssh-ed25519"
            assert conn.state is ConnectionState.FAILED
            # Nothing was written before the user accepted.
            assert env["openssh_kh"].read_text() == ""
            conn.accept_host_key(err)
            entry = env["openssh_kh"].read_text()
            assert entry.startswith("|1|")  # hashed like HashKnownHosts yes
            assert "127.0.0.1" not in entry
            assert len(entry.splitlines()) == 1
            await conn.connect()
            assert conn.connected
            await conn.close()

    run(main())


def test_changed_host_key_is_refused(env, client_key):
    async def main():
        old_key = asyncssh.generate_private_key("ssh-ed25519")
        async with ssh_server(env["tmp"], [client_key]) as server:
            env["openssh_kh"].write_text(known_hosts_line(server.port, old_key))
            conn = make_conn(env, server.port)
            with pytest.raises(HostKeyChanged) as info:
                await conn.connect()
            assert "CHANGED" in str(info.value)
            assert info.value.fingerprint == server.host_key.get_fingerprint("sha256")
            assert not info.value.retryable

    run(main())


def test_wrong_key_is_authentication_failure(env, client_key):
    async def main():
        other = asyncssh.generate_private_key("ssh-ed25519")
        async with ssh_server(env["tmp"], [other]) as server:
            trust(env, server)
            conn = make_conn(env, server.port)
            with pytest.raises(AuthenticationFailed):
                await conn.connect()

    run(main())


def test_passphrase_key(env, client_key):
    async def main():
        write_key(env["key"], client_key, passphrase="correct horse")
        async with ssh_server(env["tmp"], [client_key]) as server:
            trust(env, server)
            conn = make_conn(env, server.port)
            with pytest.raises(PassphraseRequired):
                await conn.connect()
            conn.set_passphrase("wrong")
            with pytest.raises(PassphraseRequired):
                await conn.connect()
            conn.set_passphrase("correct horse")
            await conn.connect()
            assert conn.connected
            await conn.close()

    run(main())
    # The passphrase never reaches disk: only the key file and known_hosts exist.
    assert not any(
        b"correct horse" in p.read_bytes()
        for p in env["tmp"].rglob("*")
        if p.is_file() and p != env["key"]
    )


def test_ssh_config_alias(env, client_key):
    async def main():
        async with ssh_server(env["tmp"], [client_key]) as server:
            trust(env, server)
            cfg = env["tmp"] / "alias_config"
            cfg.write_text(
                f"Host testalias\n  HostName 127.0.0.1\n  Port {server.port}\n"
                f"  User tester\n  IdentityFile {env['key']}\n"
            )
            conn = SSHConnection(
                Machine(name="alias", host="testalias"),
                env["store"],
                connect_timeout=5,
                ssh_config=[str(cfg)],
            )
            await conn.connect()
            assert (await conn.run("echo via-alias")).stdout == "via-alias\n"
            await conn.close()

    run(main())


def test_refused_port_is_retryable_network_error(env):
    async def main():
        conn = make_conn(env, 1)  # nothing listens on port 1
        with pytest.raises(ConnectionFailed) as info:
            await conn.connect()
        assert info.value.retryable

    run(main())


def test_silent_server_times_out(env):
    async def main():
        held = []

        async def hold(reader, writer):
            held.append(writer)
            await asyncio.sleep(30)

        srv = await asyncio.start_server(hold, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        conn = make_conn(env, port)
        conn.connect_timeout = 1
        loop = asyncio.get_running_loop()
        start = loop.time()
        with pytest.raises(ConnectionFailed, match="Timed out"):
            await conn.connect()
        assert loop.time() - start < 3
        srv.close()

    run(main())


def test_command_timeout(env, client_key):
    async def main():
        async with ssh_server(env["tmp"], [client_key]) as server:
            trust(env, server)
            conn = make_conn(env, server.port)
            await conn.connect()
            with pytest.raises(ConnectionFailed, match="timed out"):
                await conn.run("sleep 10", timeout=0.5)
            assert (await conn.run("echo still-usable")).stdout == "still-usable\n"
            await conn.close()

    run(main())


def test_reconnects_after_server_restart(env, client_key):
    """keep_connected notices a lost connection and reconnects with backoff (FR-MON-05)."""

    async def main():
        host_key = asyncssh.generate_private_key("ssh-ed25519")
        states = []
        stop = asyncio.Event()
        async with ssh_server(env["tmp"], [client_key], host_key=host_key) as server:
            port = server.port
            trust(env, server)
            conn = make_conn(env, port)
            task = asyncio.create_task(
                keep_connected(
                    conn,
                    Backoff(initial=0.2, maximum=0.5, jitter=0),
                    on_change=lambda c: states.append(c.state),
                    stop=stop,
                )
            )
            while not conn.connected:
                await asyncio.sleep(0.05)
            server.drop_all()
        # Server is down now: the connection must be lost and retries must fail.
        while conn.connected:
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.5)
        assert ConnectionState.FAILED in states or ConnectionState.DISCONNECTED in states
        async with ssh_server(env["tmp"], [client_key], host_key=host_key, port=port):
            while not conn.connected:
                await asyncio.sleep(0.05)
            assert (await conn.run("echo back")).stdout == "back\n"
            stop.set()
            assert await task is None
        assert conn.state is ConnectionState.DISCONNECTED

    run(main())


def test_keep_connected_stops_on_host_key_problem(env, client_key):
    async def main():
        async with ssh_server(env["tmp"], [client_key]) as server:
            conn = make_conn(env, server.port)
            result = await keep_connected(conn, Backoff(initial=0.1, jitter=0))
            assert isinstance(result, HostKeyUnknown)

    run(main())


@pytest.mark.skipif(shutil.which("ssh-agent") is None, reason="ssh-agent not installed")
def test_agent_key_without_key_file(env, client_key, tmp_path, monkeypatch):
    sock = tmp_path / "agent.sock"
    agent = subprocess.Popen(["ssh-agent", "-D", "-a", str(sock)], stdout=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if sock.exists():
                break
            subprocess.run(["sleep", "0.05"])
        monkeypatch.setenv("SSH_AUTH_SOCK", str(sock))

        async def main():
            agent_client = await asyncssh.connect_agent(str(sock))
            await agent_client.add_keys([client_key])
            agent_client.close()
            async with ssh_server(env["tmp"], [client_key]) as server:
                trust(env, server)
                conn = make_conn(env, server.port, key_path="")  # agent only
                await conn.connect()
                assert conn.connected
                await conn.close()

        run(main())
    finally:
        agent.terminate()
        agent.wait()


@pytest.mark.sshd
@pytest.mark.skipif(
    not os.environ.get("SSH_PANEL_TEST_HOST"),
    reason="set SSH_PANEL_TEST_HOST to an ~/.ssh/config alias of a real sshd",
)
def test_real_sshd(monkeypatch, tmp_path):
    """Optional: a real OpenSSH server, using the developer's own ~/.ssh config, agent and
    known_hosts (read only). Run on the developer desktop, e.g.
    SSH_PANEL_TEST_HOST=server pytest -m sshd"""
    from conftest import REAL_ENV, REAL_HOME

    monkeypatch.setenv("HOME", str(REAL_HOME))
    if REAL_ENV.get("SSH_AUTH_SOCK"):
        monkeypatch.setenv("SSH_AUTH_SOCK", REAL_ENV["SSH_AUTH_SOCK"])
    store = HostKeyStore(write_file=tmp_path / "known_hosts")  # test never writes to ~/.ssh

    async def main():
        conn = SSHConnection(Machine(name="real", host=os.environ["SSH_PANEL_TEST_HOST"]), store)
        await conn.connect()
        result = await conn.run("cat /proc/loadavg")
        assert result.exit_status == 0 and len(result.stdout.split()) == 5
        # The full read-only monitoring path (MON-02) against the real machine.
        from ssh_panel.monitoring.collectors import SSHCollector

        collector = SSHCollector(conn)
        info = await collector.static_info()
        await collector.collect()
        await asyncio.sleep(1)
        snap = await collector.collect()
        print(
            f"\n{os.environ['SSH_PANEL_TEST_HOST']}: {info.os_name}, {info.kernel}, "
            f"{info.cpu_model} x{info.cpu_count}; cpu {snap.cpu_percent:.1f}% "
            f"mem {snap.mem_percent:.0f}% disks {[d.mountpoint for d in snap.disks]} "
            f"procs {snap.process_count} missing {snap.missing}"
        )
        assert info.kernel and info.cpu_count > 0
        assert snap.cpu_percent is not None and snap.mem_total > 0 and snap.missing == ()
        assert snap.disks
        assert await collector.processes()
        await conn.close()

    run(main())
