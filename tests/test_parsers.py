from pathlib import Path

import pytest

from ssh_panel.monitoring import parsers as p
from ssh_panel.monitoring.models import CpuTimes
from ssh_panel.monitoring.script import POLL_SCRIPT

DATA = Path(__file__).parent / "data"

STAT_1 = "cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 50 0 50 400 0 0 0 0 0 0\ncpu1 50 0 50 400 0 0 0 0 0 0\nintr 1"
STAT_2 = (
    "cpu  200 0 150 850 0 0 0 0 0 0\ncpu0 100 0 75 425 0 0 0 0 0 0\ncpu1 100 0 75 425 0 0 0 0 0 0\n"
)


def test_split_sections_ignores_banner():
    text = "Welcome to server!\n@@ssh-panel:a\n1\n2\n@@ssh-panel:b\n\n@@ssh-panel:c\nx"
    assert p.split_sections(text) == {"a": "1\n2", "b": "", "c": "x"}


def test_cpu_percent_from_two_samples():
    a, b = p.parse_stat(STAT_1), p.parse_stat(STAT_2)
    # busy +150 of total +200
    assert p.cpu_percent(a["cpu"], b["cpu"]) == pytest.approx(75.0)
    assert p.core_percents(a, b) == (pytest.approx(75.0), pytest.approx(75.0))
    assert p.cpu_percent(None, b["cpu"]) is None
    assert p.cpu_percent(b["cpu"], b["cpu"]) is None


def test_cpu_counts_iowait_as_idle():
    t = p.parse_stat("cpu 10 0 10 70 10 0 0 0 0 0")["cpu"]
    assert t == CpuTimes(busy=20, total=100)


def test_meminfo_units_and_old_kernel_fallback():
    m = p.parse_meminfo("MemTotal: 1000 kB\nMemAvailable: 400 kB\nHugePages_Total: 0\n")
    assert m["MemTotal"] == 1024000 and m["MemAvailable"] == 409600 and m["HugePages_Total"] == 0
    old = p.parse_meminfo("MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 50 kB\nCached: 50 kB\n")
    assert old["MemAvailable"] == 200 * 1024


def test_loadavg_and_uptime():
    assert p.parse_loadavg("0.52 0.58 0.59 2/1310 9999") == ((0.52, 0.58, 0.59), 1310)
    assert p.parse_loadavg("") == ((0.0, 0.0, 0.0), None)
    assert p.parse_uptime("350735.47 234388.90") == pytest.approx(350735.47)
    assert p.parse_uptime("garbage") == 0.0


def test_net_dev_rates_exclude_loopback_and_handle_reset():
    head = "Inter-|   Receive  |  Transmit\n face |bytes ...|bytes ...\n"
    row = "{n}: {rx} 1 0 0 0 0 0 0 {tx} 1 0 0 0 0 0 0\n"
    a = p.parse_net_dev(
        head + row.format(n="lo", rx=5, tx=5) + row.format(n="eth0", rx=1000, tx=500)
    )
    b = p.parse_net_dev(head + row.format(n="eth0", rx=3000, tx=100))
    assert set(a) == {"eth0"}
    rates, rx, tx = p.net_rates(a, b, 2.0)
    assert rx == 1000.0 and tx == 0.0  # tx counter went down: reset, not negative
    assert p.net_rates(None, b, 2.0)[1:] == (None, None)


def test_df_typed_filters_pseudo_and_duplicates():
    disks = p.parse_df((DATA / "df_typed.txt").read_text())
    assert [d.mountpoint for d in disks] == ["/", "/boot/efi", "/mnt/My Disk"]
    root = disks[0]
    assert root.fstype == "ext4" and root.total_bytes == 490617784 * 1024
    assert root.percent == pytest.approx(100 * 211234560 / (211234560 + 254377412))


def test_df_untyped_busybox_style():
    text = "Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/root 100 40 60 40% /\n"
    (disk,) = p.parse_df(text)
    assert disk.mountpoint == "/" and disk.fstype == "" and disk.used_bytes == 40 * 1024


def test_static_info_parsing():
    info = p.parse_static(
        {
            "hostname": "tvpc\n",
            "os-release": 'NAME="Linux Mint"\nPRETTY_NAME="Linux Mint 22.3"\n# comment\n',
            "uname": "7.0.0-42-generic x86_64",
            "cpuinfo": "processor\t: 0\nmodel name\t: AMD Ryzen 5\nprocessor\t: 1\nmodel name\t: AMD Ryzen 5\n",
        }
    )
    assert (info.hostname, info.os_name, info.kernel, info.arch) == (
        "tvpc",
        "Linux Mint 22.3",
        "7.0.0-42-generic",
        "x86_64",
    )
    assert (info.cpu_model, info.cpu_count) == ("AMD Ryzen 5", 2)


def test_arm_cpuinfo_without_model_name():
    model, count = p.parse_cpuinfo(
        "processor : 0\nmodel : 1\nprocessor : 1\nModel : Raspberry Pi 4\n"
    )
    assert (model, count) == ("Raspberry Pi 4", 2)


def test_ps_parsing_keeps_spaces_in_names():
    procs = p.parse_ps(
        "    1 root      0.0  0.1 11904 systemd\n  4242 colt     12.5  3.2 523000 Web Content\nbad line\n"
    )
    assert [(x.pid, x.name) for x in procs] == [(1, "systemd"), (4242, "Web Content")]
    assert procs[1].rss_bytes == 523000 * 1024 and procs[1].cpu_percent == 12.5


def test_poll_script_is_read_only():
    """Monitoring never changes remote state (FR-MON-06): only reading commands."""
    allowed = {"LC_ALL=C;", "export", "for", "do", "echo", "cat", "done", "df", "ls", "wc", "||"}
    for line in POLL_SCRIPT.splitlines():
        first = line.split()[0]
        assert first in allowed, line
    assert "sudo" not in POLL_SCRIPT and ">" not in POLL_SCRIPT.replace("2>/dev/null", "")


def test_real_proc_files_parse():
    """Sanity check against this machine's own /proc."""
    stat = p.parse_stat(Path("/proc/stat").read_text())
    assert "cpu" in stat and stat["cpu"].total > 0
    assert p.parse_meminfo(Path("/proc/meminfo").read_text())["MemTotal"] > 0
