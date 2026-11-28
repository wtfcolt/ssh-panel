import json
import stat

import pytest

from ssh_panel.config import AppPaths, ConfigError, ConfigStore, Machine, MachineKind


def test_paths_follow_xdg(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", "relative/is/ignored")
    paths = AppPaths.default()
    assert paths.config_dir == tmp_path / "cfg" / "ssh-panel"
    assert paths.machines_file == tmp_path / "cfg" / "ssh-panel" / "machines.json"
    assert str(paths.data_dir).endswith(".local/share/ssh-panel")


def test_first_run_has_only_local_machine(tmp_path):
    machines = ConfigStore(tmp_path / "machines.json").load_machines()
    assert [m.kind for m in machines] == [MachineKind.LOCAL]


def test_round_trip_alias_and_explicit(tmp_path):
    store = ConfigStore(tmp_path / "sub" / "machines.json")
    machines = [
        Machine(name="Desktop", kind=MachineKind.LOCAL, id="local"),
        Machine(name="Server", host="server"),  # ~/.ssh/config alias
        Machine(name="TV", host="192.168.1.20", port=2222, user="me", key_path="~/.ssh/tv"),
    ]
    store.save_machines(machines)
    assert store.load_machines() == machines
    mode = stat.S_IMODE((tmp_path / "sub" / "machines.json").stat().st_mode)
    assert mode == 0o600


@pytest.mark.parametrize("secret_key", ["password", "Passphrase", "private_key"])
def test_secrets_are_refused(tmp_path, secret_key):
    path = tmp_path / "machines.json"
    path.write_text(
        json.dumps({"version": 1, "machines": [{"name": "x", "host": "h", secret_key: "s"}]})
    )
    with pytest.raises(ConfigError, match="secrets"):
        ConfigStore(path).load_machines()


def test_saved_file_contains_no_secret_fields(tmp_path):
    store = ConfigStore(tmp_path / "machines.json")
    store.save_machines([Machine(name="S", host="server")])
    entry = json.loads((tmp_path / "machines.json").read_text())["machines"][0]
    assert set(entry) == {"name", "kind", "host", "port", "user", "key_path", "id"}


@pytest.mark.parametrize(
    "entry, message",
    [
        ({"name": "", "host": "h"}, "name"),
        ({"name": "a", "host": ""}, "host"),
        ({"name": "a", "host": "bad host; rm -rf"}, "host"),
        ({"name": "a", "host": "h", "port": 70000}, "port"),
        ({"name": "a", "host": "h", "port": "22"}, "port"),
        ({"name": "a", "host": "h", "user": "x;y"}, "user"),
        ({"name": "a", "host": "h", "kind": "agent"}, "kind"),
        ({"name": "a", "host": "h", "colour": "red"}, "Unknown"),
    ],
)
def test_invalid_entries(tmp_path, entry, message):
    path = tmp_path / "machines.json"
    path.write_text(json.dumps({"version": 1, "machines": [entry]}))
    with pytest.raises(ConfigError, match=message):
        ConfigStore(path).load_machines()


def test_corrupt_file_is_reported_not_overwritten(tmp_path):
    path = tmp_path / "machines.json"
    path.write_text("{not json")
    with pytest.raises(ConfigError, match="Cannot read"):
        ConfigStore(path).load_machines()
    assert path.read_text() == "{not json"


def test_duplicate_ids_and_two_locals_rejected(tmp_path):
    store = ConfigStore(tmp_path / "m.json")
    with pytest.raises(ConfigError, match="unique"):
        store.save_machines(
            [Machine(name="a", host="h", id="1"), Machine(name="b", host="h", id="1")]
        )
    with pytest.raises(ConfigError, match="local"):
        store.save_machines(
            [Machine(name="a", kind=MachineKind.LOCAL), Machine(name="b", kind=MachineKind.LOCAL)]
        )
