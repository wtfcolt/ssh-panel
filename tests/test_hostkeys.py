import base64
import subprocess

import asyncssh
import pytest

from ssh_panel.connections.hostkeys import HostKeyStore, hash_host


def test_hash_matches_openssh_format():
    salt = bytes(range(20))
    h = hash_host("[127.0.0.1]:2222", salt)
    assert h.startswith("|1|" + base64.b64encode(salt).decode() + "|")


def test_accepted_key_is_found_by_ssh_keygen(tmp_path):
    """The hashed entry must be readable by OpenSSH itself, not just by asyncssh."""
    import shutil

    if shutil.which("ssh-keygen") is None:
        pytest.skip("ssh-keygen not installed")
    kh = tmp_path / ".ssh" / "known_hosts"
    store = HostKeyStore(trusted_files=[kh], write_file=kh)
    store.accept("example.test", 2222, asyncssh.generate_private_key("ssh-ed25519"))
    assert (kh.parent.stat().st_mode & 0o777) == 0o700
    out = subprocess.run(
        ["ssh-keygen", "-F", "[example.test]:2222", "-f", str(kh)], capture_output=True, text=True
    )
    assert out.returncode == 0 and "ssh-ed25519" in out.stdout


def test_default_write_file_is_users_known_hosts(isolated_home):
    assert HostKeyStore().write_file == isolated_home / ".ssh" / "known_hosts"
