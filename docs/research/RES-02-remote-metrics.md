# RES-02: Agentless remote metric collection

**Status:** Completed 2026-11-28 (research; method proposed with FND-01)
**Roadmap:** RES-02 · **Answers:** Q-02 · **Decisions:** TD-014 · **Risk:** RISK-01

## Objective

Collect FR-DASH-03 metrics from remote machines with no installed software, with low cost on both ends (NFR-03), robustly across distros.

## Proposed method

One SSH command per poll over the persistent connection (RES-03): send a small POSIX `sh` script on stdin (`sh -s`), which prints several `/proc` files and `df` output separated by marker lines. Parse on the desktop.

```sh
LC_ALL=C; export LC_ALL
for f in /proc/stat /proc/meminfo /proc/loadavg /proc/uptime /proc/net/dev; do echo "@@$f"; cat $f; done
echo "@@df"; df -P -k -x tmpfs -x devtmpfs -x overlay -x squashfs 2>/dev/null
echo "@@procs"; ls -d /proc/[0-9]* | wc -l
```

Sending the script on stdin avoids shell quoting issues and works whatever the user's login shell is. Marker lines let the parser ignore anything a login script might print.

### Metric sources

| Metric (FR-DASH-03) | Source | Frequency |
|---|---|---|
| CPU utilization | `/proc/stat` (difference between two polls) | Every poll |
| Memory used / available | `/proc/meminfo` (`MemTotal`, `MemAvailable`) | Every poll |
| Load average, process count | `/proc/loadavg`; `/proc/[0-9]*` count | Every poll |
| Uptime | `/proc/uptime` | Every poll |
| Network up/down | `/proc/net/dev` byte counters (difference) | Every poll |
| Storage capacity / free | `df -P -k` (POSIX output format) | Every poll (cheap); could be slower |
| CPU model, cores | `/proc/cpuinfo` | Once per connection |
| OS and kernel | `/etc/os-release`, `uname -srm` | Once per connection |
| Processes (MON-08) | `ps -eo pid,user,pcpu,pmem,rss,comm` | Only while the process view is open |

Rates (CPU %, network bytes/s) need two samples, so the first poll after connecting shows no rate.

### Same parsers for local and remote

The local collector (FR-MON-01) reads the same files directly in Python, with no SSH and no subprocess, and passes the text to the **same parser functions**. One parser set means one set of tests and identical numbers for local and remote. Measured: reading the five `/proc` files in-process takes 0.05 ms. `psutil` is not needed.

## Measured cost

| Measurement | Result |
|---|---|
| Script output size | about 4.2 KB per poll |
| Remote work per poll (run 50 times locally as `sh collect.sh`) | about 12 ms CPU time per poll, including starting `sh`, `cat`, `df`, `ls`, `wc` |
| Round trip over persistent asyncssh connection (localhost) | 14 ms median |
| At a 2 s interval | about 0.6 % of one core on the remote, about 2 KB/s of traffic |

Measured in a 4-core cloud container. A small or busy machine will differ; to re-measure on `server` and `tvpc` in MON-02.

## Robustness across distros

- `/proc` formats are kernel interfaces and stable; `LC_ALL=C` fixes number formatting.
- `df -P` is the POSIX format; `-x` excludes pseudo filesystems. BusyBox `df` may not support `-x`; then the parser filters by type instead (handle in MON-02 if needed).
- `MemAvailable` exists since Linux 3.14; older kernels are out of scope.
- If a section is missing, that metric shows "unavailable" without failing the whole poll.

## Recommendation

Adopt the batched `sh -s` script over a persistent connection, shared parsers for local and remote, static info once per connection, process list on demand (TD-014). Default poll interval: 2 s for live view (proposal for Q-04; final in RES-05).

## Remaining uncertainties

- Real costs on the owner's machines and on slow links.
- Whether the owner's remote login shells print output for non-interactive commands (the markers handle it, but it costs bytes).

## Sources consulted

- Experiments in this session (2026-11-28). Formats of `/proc/stat`, `/proc/meminfo`, `/proc/net/dev` checked from live output on Linux 6.18.
