# RES-01: GUI framework

**Status:** Completed 2026-11-28 (research; recommendation awaits owner approval with FND-01)
**Roadmap:** RES-01 · **Decision:** TD-007 · **Related:** RES-04

## Objective

Confirm whether PySide6 (the owner's stated preference) is suitable: Linux support, dark theming, charts, licensing, packaging impact, and whether an embedded terminal is possible with it.

## Findings

Verified means checked in this session (package metadata, installing and running code in a cloud container on Ubuntu 24.04 / Python 3.13). Assumption means general knowledge not verified here.

| Question | Finding | Basis |
|---|---|---|
| Current version | PySide6 6.12.0 was the latest on PyPI on 2026-11-28. | Verified (pip download) |
| Linux wheels | Wheels are tagged `cp310-abi3-manylinux_2_34_x86_64`: Python 3.10+ and glibc 2.34+ (for example Ubuntu 22.04+, Debian 12+, Fedora 35+). | Verified tag; distro mapping is an assumption |
| License | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (PySide6 and shiboken6). | Verified (package metadata) |
| Minimal install | `PySide6-Essentials` contains QtCore/QtGui/QtWidgets. `PySide6-Addons` adds QtCharts, QtGraphs and others. | Verified (installed) |
| System libraries | On a bare Ubuntu container PySide6 needed `libegl1`, `libgl1`, `libxkbcommon0`, `libfontconfig1`, `libdbus-1-3`, and QTermWidget also `libopengl0`. A normal desktop has these. | Verified |
| Headless testing | `QT_QPA_PLATFORM=offscreen` creates widgets with no display, so GUI smoke tests can run in CI. | Verified |
| Dark theme | Qt's built-in "Fusion" style plus a custom `QPalette` (and a small stylesheet) gives a consistent dark theme regardless of the desktop theme. | Assumption (standard Qt practice); to be shown in FND-02 |
| Embedded terminal | Possible: a maintained PySide6 binding of QTermWidget installs from a wheel and starts a shell (see RES-04). | Verified |

### Charts and graphs

| Option | License | Notes |
|---|---|---|
| Qt Graphs | GPL-3.0 only in Qt open source (listed under "Modules available under GNU General Public License v3" on the Qt 6.12 licensing page). | Newer Qt charting module |
| Qt Charts | Not listed on the Qt 6.12 licensing page; its license was **not verified** in this session. | Ships in PySide6-Addons |
| pyqtgraph 0.14.0 | MIT (verified, package metadata). Depends on numpy. | Pure Python, designed for fast live plotting |
| Custom `QPainter` sparklines | No dependency | Enough for small dashboard sparklines |

Charts are needed for HIST-02 (Phase 3), not Phase 1/2. Recommendation for then: pyqtgraph for detail graphs, plain `QPainter` for dashboard sparklines. Decide in HIST-02.

## Alternatives considered (briefly)

- **PyQt6:** same Qt underneath, but GPL or commercial only. No advantage over PySide6 here.
- **GTK (PyGObject):** fits GNOME, but the only mature terminal widget (VTE) and the owner's preference point to Qt; GTK charting and theming is not better. Not researched further.
- **Web UI (browser or Electron-like):** heavier, against NFR-03. Rejected.

## Recommendation

Confirm **PySide6** (TD-007 from Preferred to Proposed final), Fusion style with a dark palette, Python 3.11+ (3.11 is the floor set by the terminal binding, RES-04). Install `PySide6` with pip in a virtual environment; do not depend on distro-packaged PySide6 versions.

## Remaining uncertainties

- Qt Charts license (only matters if Qt Charts is chosen in HIST-02).
- The owner's desktop distro (Q-01): it must have glibc 2.34+ for the current wheels.

## Sources consulted

- PyPI package metadata for PySide6-Essentials 6.12.0, shiboken6 6.12.0, pyqtgraph 0.14.0 (installed with pip, 2026-11-28).
- Qt licensing page, Qt 6.12: https://doc.qt.io/qt/licensing.html
