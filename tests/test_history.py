"""History store (HIST-01, HIST-03, HIST-04) and settings."""

import json
import sqlite3
import time

import pytest
from PySide6.QtCore import QCoreApplication

from ssh_panel.config.models import ConfigError
from ssh_panel.config.settings import AppSettings, SettingsStore
from ssh_panel.history.store import (
    TIER_MINUTE,
    TIER_QUARTER,
    TIER_RAW,
    HistoryStore,
    Retention,
    _thin,
    tier_for_window,
)
from ssh_panel.monitoring.models import DiskUsage, Snapshot

DAY = 86400.0


def snap(cpu=10.0, mem_avail=600, disk_used=50):
    return Snapshot(
        timestamp=0, cpu_percent=cpu, cpu_core_percent=(), mem_total=1000,
        mem_available=mem_avail, swap_total=0, swap_free=0, load_avg=(0.5, 0.4, 0.3),
        uptime_s=10, process_count=5,
        disks=(DiskUsage("/dev/sda1", "/", "ext4", 100, disk_used, 100 - disk_used),),
        net=(), net_rx_per_s=100.0, net_tx_per_s=50.0,
    )  # fmt: skip


@pytest.fixture
def qapp():
    return QCoreApplication.instance() or QCoreApplication([])


@pytest.fixture
def store(tmp_path):
    s = HistoryStore(tmp_path / "data" / "history.sqlite3", maintenance_every_s=3600)
    s.start()
    yield s
    s.stop()


def wait_signal(qapp, signal, timeout=5.0):
    got = []
    signal.connect(lambda *a: got.append(a))
    deadline = time.monotonic() + timeout
    while not got and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert got, "signal not received"
    return got[0]


def rows(store, tier):
    with sqlite3.connect(store.path) as c:
        return c.execute(
            "SELECT machine, ts, cpu FROM samples WHERE tier=? ORDER BY ts", (tier,)
        ).fetchall()


def test_tier_choice_follows_retention():
    r = Retention()
    assert tier_for_window(3600, r) == TIER_RAW
    assert tier_for_window(DAY, r) == TIER_RAW
    assert tier_for_window(7 * DAY, r) == TIER_MINUTE
    assert tier_for_window(365 * DAY, r) == TIER_QUARTER


def test_records_and_queries_series(qapp, store):
    now = time.time()
    for i in range(30):
        store.record("m1", snap(cpu=float(i)), ts=now - 60 + i * 2)
    store.record("other", snap(cpu=99.0), ts=now - 10)
    rid = store.request_series("m1", 3600)
    request_id, machine, series = wait_signal(qapp, store.series_ready)
    assert (request_id, machine) == (rid, "m1")
    assert [v for _, v in series["cpu"]] == [float(i) for i in range(30)]
    assert series["mem_pct"][0][1] == pytest.approx(40.0)
    assert series["disk_pct"][0][1] == pytest.approx(50.0)
    assert series["net_rx"][0][1] == 100.0


def test_downsampling_and_retention(qapp, store):
    now = 100 * DAY  # fixed clock, aligned to a day
    # Two minutes of raw samples two days ago, and two minutes an hour ago.
    for base in (now - 2 * DAY, now - 3600):
        for i in range(60):
            store.record("m", snap(cpu=float(i % 2) * 100), ts=base + i * 2)
    store.maintain_now(now)
    store.flush()
    minute = rows(store, TIER_MINUTE)
    assert len(minute) == 4 and all(cpu == pytest.approx(50.0) for _, _, cpu in minute)
    # Raw samples older than 24 h are gone; the recent ones stay.
    raw = rows(store, TIER_RAW)
    assert raw and min(ts for _, ts, _ in raw) >= now - DAY
    quarter = rows(store, TIER_QUARTER)
    assert len(quarter) == 2  # one 15-minute bucket per burst
    # Running maintenance again does not duplicate buckets.
    store.maintain_now(now)
    store.flush()
    assert len(rows(store, TIER_MINUTE)) == 4


def test_long_windows_read_rollups(qapp, store):
    now = time.time() // 60 * 60  # aligned to a minute
    for i in range(120):
        store.record("m", snap(cpu=20.0), ts=now - 3 * DAY + i * 2)
    store.maintain_now(now)
    store.flush()
    store.request_series("m", 7 * DAY, end=now)
    _, _, series = wait_signal(qapp, store.series_ready)
    assert len(series["cpu"]) == 4  # four 1-minute averages
    assert all(v == pytest.approx(20.0) for _, v in series["cpu"])


def test_latest_per_machine_for_last_known_values(qapp, store):
    now = time.time()
    store.record("a", snap(cpu=1.0), ts=now - 100)
    store.record("a", snap(cpu=2.0), ts=now - 50)
    store.record("b", snap(cpu=3.0), ts=now - 10)
    store.request_latest()
    (latest,) = wait_signal(qapp, store.latest_ready)
    assert latest["a"]["cpu"] == 2.0 and latest["b"]["cpu"] == 3.0
    assert latest["a"]["ts"] == pytest.approx(now - 50)


def test_disks_recorded_every_15_minutes(qapp, store):
    now = time.time()
    for i in range(10):
        store.record("m", snap(disk_used=40 + i), ts=now - 2000 + i * 2)
    store.record("m", snap(disk_used=60), ts=now - 2000 + 901)
    store.request_disks("m", 3600)
    _, _, disks = wait_signal(qapp, store.disks_ready)
    assert [round(v) for _, v in disks["/"]] == [40, 60]


def test_unwritable_location_disables_history_without_crashing(tmp_path, qapp):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    s = HistoryStore(blocker / "history.sqlite3")
    s.start()
    s.record("m", snap())
    s.flush(timeout=3)
    s.stop()
    assert s.error and "History disabled" in s.error


def test_thin_averages_and_keeps_disk_max():
    data = [(float(i), float(i), *([0.0] * 6), float(i)) for i in range(100)]
    thinned = _thin(data, 10)
    assert len(thinned) == 10
    assert thinned[0][1] == pytest.approx(4.5) and thinned[0][-1] == 9.0


def test_settings_round_trip_and_validation(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    assert store.load() == AppSettings()
    store.save(AppSettings(poll_interval_s=5, external_terminal="konsole -e"))
    assert store.load().poll_interval_s == 5 and store.load().external_terminal == "konsole -e"
    (tmp_path / "settings.json").write_text(json.dumps({"poll_interval_s": 0.1}))
    with pytest.raises(ConfigError):
        store.load()
    (tmp_path / "settings.json").write_text(json.dumps({"unknown": 1, "poll_interval_s": True}))
    assert store.load() == AppSettings()


def test_chart_segments_break_at_gaps():
    from ssh_panel.ui.chart import _segments

    pts = [(0, 1), (2, 1), (4, 1), (500, 1), (2000, 1)]
    assert [len(s) for s in _segments(pts, 60)] == [3, 1, 1]
    assert [len(s) for s in _segments(pts, 1800)] == [5]
