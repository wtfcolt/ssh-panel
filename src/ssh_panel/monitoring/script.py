"""Commands sent to remote machines. All of them only read (TD-010, FR-MON-06).

They are POSIX ``sh`` scripts sent on stdin to ``sh -s`` (RES-02), so the user's login
shell and quoting rules do not matter. Output sections are separated by marker lines
that ``parsers.split_sections`` understands.
"""

from __future__ import annotations

from ssh_panel.monitoring.parsers import SECTION_MARK

_M = SECTION_MARK

POLL_SCRIPT = f"""\
LC_ALL=C; export LC_ALL
for f in stat meminfo loadavg uptime net/dev; do echo "{_M}$f"; cat /proc/$f 2>/dev/null; done
echo "{_M}df"; df -P -k -T 2>/dev/null || df -P -k 2>/dev/null
echo "{_M}procs"; ls -d /proc/[0-9]* 2>/dev/null | wc -l
"""

STATIC_SCRIPT = f"""\
LC_ALL=C; export LC_ALL
echo "{_M}hostname"; (hostname 2>/dev/null || cat /proc/sys/kernel/hostname)
echo "{_M}os-release"; cat /etc/os-release 2>/dev/null || cat /usr/lib/os-release 2>/dev/null
echo "{_M}uname"; uname -rm
echo "{_M}cpuinfo"; cat /proc/cpuinfo
"""

# On demand only, while a process view is open (RES-02). Trailing '=' removes headers.
PS_COMMAND = "LC_ALL=C ps -eo pid=,user=,pcpu=,pmem=,rss=,comm="
