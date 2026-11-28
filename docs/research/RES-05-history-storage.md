# RES-05: Local historical metric storage

**Status:** Completed 2026-11-28 · **Roadmap:** RES-05 · **Answers:** Q-03, Q-04 · **Decision:** TD-019

## Objective

Choose how ssh-panel stores metric history on the desktop (FR-HIST-01/03/04/06), and the default polling interval and retention.

## Owner decision (2026-11-28)

Chosen on a decision card: **poll every 2 s; keep every sample for 1 day, 1-minute averages for 30 days, and 15-minute averages for a year.** History is collected while ssh-panel runs (background collection would need the tray icon, ALRT-07, which is not approved yet).

## Options considered

| Option | Notes |
|---|---|
| **SQLite** (Python `sqlite3`, stdlib) | Single file, no server, no new dependency, transactional, fast indexed range queries. |
| Plain files (CSV / JSON lines per day) | Simple to write, but range queries, downsampling and retention need custom code; no atomicity. |
| Time-series databases (e.g. a separate server) | Far more than needed for three machines; a service to run, against NFR-03. Not researched further. |

## Measurements (cloud container, Python 3.13, SQLite 3.53.1)

Schema: one `WITHOUT ROWID` table keyed by `(machine, tier, ts)` with CPU, memory, swap, load, network rates and fullest-disk percent; WAL journal, `synchronous=NORMAL`.

| Test | Result |
|---|---|
| Insert 1 day at 2 s for 3 machines (129,600 rows) | 0.31 s total |
| File size for that day | 8.95 MB (about 3 MB per machine per day of raw samples) |
| Query last hour for one machine (1,800 rows) | 1.6 ms |
| Query a full day for one machine (43,200 rows) | 18 ms |
| Downsample a day to 1-minute averages | 103 ms |
| Single insert + commit | about 0.01 ms |

Steady-state size with the chosen retention, per machine: raw 1 day ≈ 3 MB, 1-minute for 30 days (43,200 rows) ≈ 3 MB, 15-minute for a year (35,040 rows) ≈ 2.5 MB, so roughly 8 to 9 MB per machine. Disk usage per mount is stored separately every 15 minutes (small).

## Design

- File: `$XDG_DATA_HOME/ssh-panel/history.sqlite3` (default `~/.local/share/ssh-panel/`).
- Tiers: 0 = every poll, 1 = 1-minute averages, 2 = 15-minute averages. CPU, memory, load and network use the average; disk percent uses the maximum.
- A dedicated writer thread owns the connection: the monitoring loop and the GUI never wait on disk. Snapshots are queued and committed in batches. Graph queries also run on that thread and come back through a Qt signal.
- Maintenance once a minute: roll completed minutes into tier 1 and completed quarter hours into tier 2, then delete rows older than each tier's retention.
- Graph queries pick the finest tier that covers the requested window (1 h and 6 h: raw; 24 h: raw; 7 and 30 days: 1-minute; 1 year: 15-minute), then thin points to the widget width.
- Last-known values (FR-HIST-05): on startup the newest sample per machine is shown, marked "not live", until fresh data arrives.

## Remaining uncertainties

- The developer desktop runs Python 3.12 with Ubuntu noble's SQLite (expected 3.45); nothing used needs a newer version. Measured only in the cloud.
- Background collection while the window is closed depends on ALRT-07 (tray), not approved.

## Sources consulted

- Measurements above (script run in this session).
- Python `sqlite3` module in the standard library (version printed at runtime).
