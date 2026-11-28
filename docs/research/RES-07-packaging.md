# RES-07: Packaging, distribution and updates

**Status:** Completed 2026-11-28. **Feeds:** Q-09, PKG-01, PKG-02.

## Question

How should ssh-panel be installed and updated on the owner's Linux Mint 22.3 desktop (and possibly the TV-PC), given that it is a PySide6 app that runs the system `ssh`, reads `~/.ssh`, talks to the SSH agent, and launches terminals?

## Constraints found

- **Size:** `pyside6-qtermwidget` depends on the full `PySide6` (Essentials + Addons), not only Essentials. Installed, `PySide6` is about 650 MB in a venv (measured in the cloud, Python 3.13). The Addons wheel alone is 175 MB to download (seen on the desktop).
- **The owner's internet is slow** (2026-11-28: a 175 MB download stalled and took many minutes). Whatever we choose should not re-download Qt on every update.
- **Needs the real system:** system `ssh`, `~/.ssh/config`, `known_hosts`, the agent socket, `notify-send`, the tray, and external terminals. A sandbox gets in the way of each of these.

## Options tried or assessed

| Option | What it is | Measured / found | Update cost | Fit |
|---|---|---|---|---|
| **A. Install script + venv** | `./install.sh` in the git checkout creates `~/.local/share/ssh-panel/venv`, installs the app, adds `~/.local/bin/ssh-panel`, a menu entry and an icon. | Uses the same pip install already verified on the desktop. | `git pull` + reinstall of the small app package only; Qt re-downloads only when the pinned Qt version changes. | Best for this setup. |
| **B. PyInstaller bundle / AppImage** | One frozen folder (or AppImage file) with Python and Qt inside. | Built in the cloud with PyInstaller 6.22: 209 MB one-folder bundle in 16 s; frozen app opened an embedded terminal and polled the local machine offscreen. Must be built on the oldest target (Ubuntu 24.04 / Mint 22 base) because of glibc. Qt's xcb plugin needs `libxcb-cursor0` etc. on the host anyway. | The whole ~200 MB file per update. | Works, but heavy for slow internet. |
| **C. .deb package** | `apt install ./ssh-panel.deb`, bundling a venv or frozen build. | Not built; same payload size as B plus packaging upkeep. | ~200 MB per update. | More upkeep, no gain for one owner. |
| **D. Flatpak / Snap** | Sandboxed app stores. | Sandboxing blocks or complicates `ssh`, `~/.ssh`, agent socket, spawning terminals. | Delta updates. | Poor fit; rejected. |
| **E. pipx** | `pipx install git+…` | pipx is not installed on the desktop by default (`apt install pipx`); no menu entry. | Like A. | A covers it without another tool. |

## Recommendation

Option A: an install script with a user-level venv, a launcher, a desktop menu entry and an icon, no root needed (apart from the one-time `apt install python3-venv libxcb-cursor0`, already done on the desktop). Updates with `ssh-panel-update` (or Help → Update in the app): `git pull --ff-only`, then reinstall the app; Qt only downloads again when its pinned version changes. Keep option B as a later choice if the app is ever shared with others.

## Sources

Measurements in this repository's cloud session (PyInstaller 6.22.3, PySide6 6.11.2, pyside6-qtermwidget 0.6.6.11.2), the desktop install log of 2026-11-28, and `pip show pyside6-qtermwidget` (Requires: PySide6, PySide6_Essentials, shiboken6).
