"""Human-readable formatting for the UI."""

from __future__ import annotations


def human_bytes(n: float | None, suffix: str = "") -> str:
    if n is None:
        return "–"
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if abs(n) < 1024 or unit == "PiB":
            return f"{n:.0f} {unit}{suffix}" if unit == "B" else f"{n:.1f} {unit}{suffix}"
        n /= 1024
    return f"{n:.1f} PiB{suffix}"


def human_rate(n: float | None) -> str:
    return human_bytes(n, "/s")


def percent(value: float | None) -> str:
    return "–" if value is None else f"{value:.0f}%"


def uptime(seconds: float | None) -> str:
    if not seconds:
        return "–"
    s = int(seconds)
    days, s = divmod(s, 86400)
    hours, s = divmod(s, 3600)
    minutes = s // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"
