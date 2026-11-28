# RES-04: Embedded terminal

**Status:** Completed 2026-11-28 (research; recommendation awaits owner approval with FND-01)
**Roadmap:** RES-04 · **Decisions:** TD-013, TD-017 · **Risks:** RISK-03, RISK-05, RISK-06

## Objective

Find a terminal-emulator widget for PySide6 that can run a local shell and an SSH session, with tabs/splits, copy/paste, and history (FR-TERM-*), plus a way to open an external terminal.

## Options

| Option | What it is | License | Checked here |
|---|---|---|---|
| **pyside6-qtermwidget** | Shiboken6 bindings for LXQt's QTermWidget (the widget inside QTerminal, Qt 6, C++). Wheels for CPython 3.11-3.13 on manylinux_2_34 x86-64 and macOS ARM64. Latest on PyPI page: 0.5.6.11.1 (Jul 2026); pip installed 0.6.6.11.2 on 2026-11-28. One maintainer. | GPL-3.0 (bindings), GPLv2+ (QTermWidget) | Installed; created a widget running `/bin/sh` offscreen. |
| **termqt** 1.1 | Pure Python terminal widget, PyQt5/6 and PySide2/6 through qtpy, implements "a subset" of VT100/xterm. Author says it is not a fully functional terminal and time is not guaranteed. | LGPL-2.1 | Imported. |
| **anytermqt** 0.1.0 | C++ emulation core plus Qt widget with PySide6 bindings; tied to one exact PySide6 version; very new. | GPL-3.0 | Page read only. |
| **pyte + own widget** | pyte 0.8.2 is a VT emulator in pure Python; we would write the Qt rendering, input, selection, and scrollback. | LGPL-3.0 | Installed only. Large amount of work. |
| Embedding an external terminal window (XEmbed) | X11-only, does not work on Wayland. | n/a | Rejected without testing. |

## Findings

- QTermWidget is the only option that is a full, mature terminal (it is QTerminal's engine): colors, scrollback, selection, copy/paste, color schemes, and its own PTY. Its README states the only runtime dependency is qtbase 6.6.0 or later.
- `QTermWidget.setShellProgram()` plus `startShellProgram()` runs any program in its PTY. Running `ssh <alias>` there gives an SSH terminal that behaves exactly like the owner's normal terminal (RES-03): it reads `~/.ssh/config`, uses the agent, and asks for passphrases itself, so the app never sees them.
- **Version pin:** installing pyside6-qtermwidget **downgraded PySide6 from 6.12.0 to 6.11.2**. The binding is built for an exact PySide6 version, so PySide6 upgrades must wait for it (RISK-05).
- **License:** importing QTermWidget makes the application a combined GPL work. That is fine for a personal or open-source GPL-3.0 project, but it decides the project's license if it is ever distributed (RISK-06, Q-11).
- **Tabs and splits** are ours to build with `QTabWidget` and `QSplitter`, one widget per session; nothing in the widget prevents it.
- **Command history** (FR-TERM-06) is the shell's own history inside the terminal; the widget also keeps scrollback.
- **External terminal** (FR-TERM-10): run a configurable command, defaulting to `x-terminal-emulator -e ssh <alias>` where available, otherwise a user-set terminal (for example `konsole -e`, `gnome-terminal --`). Each desktop names its terminal differently, so this needs a setting.

## Recommendation

- **Embedded terminal: pyside6-qtermwidget**, running the user's shell for the local machine and `ssh <alias or host>` for remote machines (TD-013, TD-017).
- **Fallback:** termqt (LGPL, pure Python) if the binding stops being maintained or blocks a needed PySide6 upgrade. Keep the terminal behind a small interface (`TerminalSession`) so the widget can be swapped.
- Pin PySide6 to the version the binding requires in the dependency file.

## Remaining uncertainties

- Behaviour on Wayland and with the owner's fonts and input methods (to check in TERM-01 on the developer desktop).
- Long-term maintenance of the binding (one maintainer).
- Project license choice (Q-11).

## Sources consulted

- https://pypi.org/project/pyside6-qtermwidget/
- https://github.com/lxqt/qtermwidget (requested as github.com/lxde/qtermwidget)
- https://github.com/TerryGeng/termqt
- https://pypi.org/project/anytermqt/
- PyPI metadata for pyte 0.8.2 and termqt 1.1 (installed with pip).
- Experiments in this session (2026-11-28).
