"""SQLite history store with tiered downsampling and retention (HIST-01, HIST-03).

All database work happens on one dedicated thread that owns the connection. Callers
(the monitoring loop, the GUI) only enqueue work, so they never wait on disk.
Results of queries come back through the ``series_ready`` / ``latest_ready`` signals.
"""

from __future__ import annotations

import logging
import queue
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ssh_panel.monitoring.models import Snapshot

log = logging.getLogger(__name__)

TIER_RAW, TIER_MINUTE, TIER_QUARTER = 0, 1, 2
TIER_SECONDS = {TIER_MINUTE: 60, TIER_QUARTER: 900}
DISK_EVERY_S = 900

METRICS = ("cpu", "mem_pct", "mem_used", "swap_used", "load1", "net_rx", "net_tx", "disk_pct")


@dataclass(frozen=True)
class Retention:
    """How long each tier is kept (owner decision 2026-11-28, Q-04)."""

    raw_hours: float = 24
    minute_days: float = 30
    quarter_days: float = 365

    def cutoffs(self, now: float) -> dict[int, float]:
        return {
            TIER_RAW: now - self.raw_hours * 3600,
            TIER_MINUTE: now - self.minute_days * 86400,
            TIER_QUARTER: now - self.quarter_days * 86400,
        }


def tier_for_window(seconds: float, retention: Retention) -> int:
    """Finest tier whose retention covers the window."""
    if seconds <= retention.raw_hours * 3600:
        return TIER_RAW
    if seconds <= retention.minute_days * 86400:
        return TIER_MINUTE
    return TIER_QUARTER


SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    machine TEXT NOT NULL, tier INTEGER NOT NULL, ts REAL NOT NULL,
    cpu REAL, mem_pct REAL, mem_used INTEGER, swap_used INTEGER, load1 REAL,
    net_rx REAL, net_tx REAL, disk_pct REAL,
    PRIMARY KEY (machine, tier, ts)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS disks (
    machine TEXT NOT NULL, mount TEXT NOT NULL, ts REAL NOT NULL,
    used INTEGER, total INTEGER,
    PRIMARY KEY (machine, mount, ts)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""
SCHEMA_VERSION = "1"


def snapshot_row(machine_id: str, snap: Snapshot, ts: float) -> tuple:
    fullest = max((d.percent for d in snap.disks), default=None)
    return (
        machine_id, TIER_RAW, ts, snap.cpu_percent, snap.mem_percent if snap.mem_total else None,
        snap.mem_used, snap.swap_total - snap.swap_free, snap.load_avg[0],
        snap.net_rx_per_s, snap.net_tx_per_s, fullest,
    )  # fmt: skip


class HistoryStore(QObject):
    # request id, machine id, {metric: [(ts, value), ...]}
    series_ready = Signal(int, str, object)
    # {machine id: {"ts": float, metric: value, ...}}
    latest_ready = Signal(object)
    # request id, machine id, {mount: [(ts, percent), ...]}
    disks_ready = Signal(int, str, object)

    def __init__(
        self,
        path: Path,
        retention: Retention | None = None,
        maintenance_every_s: float = 60.0,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.path = Path(path)
        self.retention = retention or Retention()
        self.maintenance_every_s = maintenance_every_s
        self._queue: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._last_disk: dict[str, float] = {}
        self._next_request = 0
        self._lock = threading.Lock()
        self.error: str | None = None

    # ---- lifecycle ----------------------------------------------------------------------

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="ssh-panel-history", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        if self._thread is not None:
            self._queue.put(("stop",))
            self._thread.join(timeout)
            self._thread = None

    def flush(self, timeout: float = 5.0) -> None:
        """Block until everything queued so far is written (used by tests and shutdown)."""
        done = threading.Event()
        self._queue.put(("sync", done))
        done.wait(timeout)

    # ---- thread-safe API ----------------------------------------------------------------

    def record(self, machine_id: str, snap: Snapshot, ts: float | None = None) -> None:
        ts = time.time() if ts is None else ts
        disks = None
        if snap.disks and ts - self._last_disk.get(machine_id, 0) >= DISK_EVERY_S:
            self._last_disk[machine_id] = ts
            disks = [
                (machine_id, d.mountpoint, ts, d.used_bytes, d.used_bytes + d.free_bytes)
                for d in snap.disks
            ]
        self._queue.put(("record", snapshot_row(machine_id, snap, ts), disks))

    def set_retention(self, retention: Retention) -> None:
        self.retention = retention
        self._queue.put(("maintain",))

    def request_series(
        self, machine_id: str, window_s: float, max_points: int = 600, end: float | None = None
    ) -> int:
        with self._lock:
            self._next_request += 1
            request_id = self._next_request
        self._queue.put(("series", request_id, machine_id, window_s, max_points, end))
        return request_id

    def request_disks(self, machine_id: str, window_s: float, end: float | None = None) -> int:
        with self._lock:
            self._next_request += 1
            request_id = self._next_request
        self._queue.put(("disks", request_id, machine_id, window_s, end))
        return request_id

    def request_latest(self) -> None:
        self._queue.put(("latest",))

    def maintain_now(self, now: float | None = None) -> None:
        self._queue.put(("maintain", now))

    # ---- writer thread ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript(SCHEMA)
        conn.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
        conn.commit()
        return conn

    def _run(self) -> None:
        try:
            conn = self._connect()
        except (sqlite3.Error, OSError) as exc:
            self.error = f"History disabled: cannot open {self.path}: {exc}"
            log.error(self.error)
            self._drain_without_db()
            return
        next_maintenance = time.monotonic() + self.maintenance_every_s
        pending = 0
        while True:
            try:
                item = self._queue.get(timeout=1.0)
            except queue.Empty:
                item = None
            try:
                if item is None:
                    pass
                elif item[0] == "stop":
                    conn.commit()
                    conn.close()
                    return
                elif item[0] == "record":
                    conn.execute(
                        "INSERT OR REPLACE INTO samples VALUES (?,?,?,?,?,?,?,?,?,?,?)", item[1]
                    )
                    if item[2]:
                        conn.executemany("INSERT OR REPLACE INTO disks VALUES (?,?,?,?,?)", item[2])
                    pending += 1
                elif item[0] == "sync":
                    conn.commit()
                    pending = 0
                    item[1].set()
                elif item[0] == "maintain":
                    conn.commit()
                    self._maintain(conn, item[1] if len(item) > 1 else None)
                elif item[0] == "series":
                    conn.commit()
                    self._series(conn, *item[1:])
                elif item[0] == "disks":
                    conn.commit()
                    self._disks(conn, *item[1:])
                elif item[0] == "latest":
                    conn.commit()
                    self._latest(conn)
                # Batch commits: at most every 32 records or when the queue goes quiet.
                if pending and (pending >= 32 or self._queue.empty()):
                    conn.commit()
                    pending = 0
                if time.monotonic() >= next_maintenance:
                    next_maintenance = time.monotonic() + self.maintenance_every_s
                    self._maintain(conn, None)
            except sqlite3.Error as exc:
                log.warning("History database error: %s", exc)
                if item is not None and item[0] == "sync":
                    item[1].set()

    def _drain_without_db(self) -> None:
        while True:
            item = self._queue.get()
            if item[0] == "stop":
                return
            if item[0] == "sync":
                item[1].set()

    def _maintain(self, conn: sqlite3.Connection, now: float | None) -> None:
        now = time.time() if now is None else now
        cols = (
            "AVG(cpu), AVG(mem_pct), AVG(mem_used), AVG(swap_used), AVG(load1), "
            "AVG(net_rx), AVG(net_tx), MAX(disk_pct)"
        )
        for tier, src in ((TIER_MINUTE, TIER_RAW), (TIER_QUARTER, TIER_MINUTE)):
            size = TIER_SECONDS[tier]
            complete_before = (now // size) * size  # only roll up finished buckets
            row = conn.execute("SELECT MAX(ts) FROM samples WHERE tier=?", (tier,)).fetchone()
            start = row[0] + size if row and row[0] is not None else 0
            conn.execute(
                f"INSERT OR REPLACE INTO samples SELECT machine, ?, CAST(ts / ? AS INTEGER) * ?,"
                f" {cols} FROM samples WHERE tier=? AND ts >= ? AND ts < ?"
                " GROUP BY machine, CAST(ts / ? AS INTEGER)",
                (tier, size, size, src, start, complete_before, size),
            )
        for tier, cutoff in self.retention.cutoffs(now).items():
            conn.execute("DELETE FROM samples WHERE tier=? AND ts < ?", (tier, cutoff))
        conn.execute("DELETE FROM disks WHERE ts < ?", (now - self.retention.quarter_days * 86400,))
        conn.commit()

    def _series(self, conn, request_id, machine_id, window_s, max_points, end) -> None:
        end = time.time() if end is None else end
        tier = tier_for_window(window_s, self.retention)
        rows = conn.execute(
            f"SELECT ts, {', '.join(METRICS)} FROM samples WHERE machine=? AND tier=?"
            " AND ts >= ? AND ts <= ? ORDER BY ts",
            (machine_id, tier, end - window_s, end),
        ).fetchall()
        if tier != TIER_RAW:
            # The newest part of the window is not rolled up yet: add raw samples for it.
            last = rows[-1][0] + TIER_SECONDS[tier] if rows else end - window_s
            rows += conn.execute(
                f"SELECT ts, {', '.join(METRICS)} FROM samples WHERE machine=? AND tier=?"
                " AND ts >= ? AND ts <= ? ORDER BY ts",
                (machine_id, TIER_RAW, last, end),
            ).fetchall()
        rows = _thin(rows, max_points)
        series = {
            m: [(r[0], r[i + 1]) for r in rows if r[i + 1] is not None]
            for i, m in enumerate(METRICS)
        }
        self.series_ready.emit(request_id, machine_id, series)

    def _disks(self, conn, request_id, machine_id, window_s, end) -> None:
        end = time.time() if end is None else end
        out: dict[str, list] = {}
        for mount, ts, used, total in conn.execute(
            "SELECT mount, ts, used, total FROM disks WHERE machine=? AND ts >= ? AND ts <= ?"
            " ORDER BY ts",
            (machine_id, end - window_s, end),
        ):
            if total:
                out.setdefault(mount, []).append((ts, 100.0 * used / total))
        self.disks_ready.emit(request_id, machine_id, out)

    def _latest(self, conn) -> None:
        latest = {}
        for row in conn.execute(
            f"SELECT s.machine, s.ts, {', '.join('s.' + m for m in METRICS)} FROM samples s"
            " JOIN (SELECT machine, MAX(ts) AS ts FROM samples WHERE tier=0 GROUP BY machine) l"
            " ON s.machine = l.machine AND s.ts = l.ts AND s.tier = 0"
        ):
            latest[row[0]] = {"ts": row[1], **dict(zip(METRICS, row[2:], strict=True))}
        self.latest_ready.emit(latest)


def _thin(rows: list, max_points: int) -> list:
    """Reduce to about ``max_points`` by averaging neighbouring rows (keeps peaks visible
    better than skipping; disk_pct takes the max)."""
    if max_points <= 0 or len(rows) <= max_points:
        return rows
    step = len(rows) / max_points
    out = []
    i = 0.0
    while int(i) < len(rows):
        chunk = rows[int(i) : int(i + step) or int(i) + 1]
        i += step
        if not chunk:
            break
        merged = [sum(r[0] for r in chunk) / len(chunk)]
        for col in range(1, len(chunk[0])):
            vals = [r[col] for r in chunk if r[col] is not None]
            if not vals:
                merged.append(None)
            elif METRICS[col - 1] == "disk_pct":
                merged.append(max(vals))
            else:
                merged.append(sum(vals) / len(vals))
        out.append(tuple(merged))
    return out
