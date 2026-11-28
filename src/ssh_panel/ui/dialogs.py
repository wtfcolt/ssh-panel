"""Dialogs: machine settings (MON-06), host-key review, passphrase, SSH guide (MON-07)."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.config.models import ConfigError, Machine, MachineKind
from ssh_panel.monitoring.models import MachineStatus
from ssh_panel.ui.theme import COLORS


class MachineDialog(QDialog):
    """Add or edit one machine. Never asks for a password (FR-SSH-01)."""

    def __init__(self, machine: Machine | None = None, allow_local: bool = True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit machine" if machine else "Add machine")
        self.machine = copy.copy(machine) if machine else Machine(name="", host="")
        self.kind = QComboBox()
        self.kind.addItem("Remote machine (SSH)", MachineKind.SSH)
        if allow_local or self.machine.kind is MachineKind.LOCAL:
            self.kind.addItem("This computer (local)", MachineKind.LOCAL)
        self.kind.setCurrentIndex(max(0, self.kind.findData(self.machine.kind)))
        self.name = QLineEdit(self.machine.name)
        self.host = QLineEdit(self.machine.host)
        self.host.setPlaceholderText("hostname, IP address, or ~/.ssh/config alias (e.g. server)")
        self.port = QSpinBox()
        self.port.setRange(0, 65535)
        self.port.setSpecialValueText("From ~/.ssh/config, else 22")
        self.port.setValue(self.machine.port or 0)
        self.user = QLineEdit(self.machine.user)
        self.user.setPlaceholderText("From ~/.ssh/config, else your user name")
        self.key = QLineEdit(self.machine.key_path)
        self.key.setPlaceholderText("Optional. Default: SSH agent, ~/.ssh/config, default keys")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        key_row = QHBoxLayout()
        key_row.addWidget(self.key, 1)
        key_row.addWidget(browse)
        self.error = QLabel()
        self.error.setStyleSheet(f"color: {COLORS['error']};")
        self.error.setWordWrap(True)
        note = QLabel(
            "ssh-panel never stores passwords or passphrases. Machines use key "
            "authentication; see Help → SSH setup guide."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"color: {COLORS['muted']};")

        form = QFormLayout()
        form.addRow("Type", self.kind)
        form.addRow("Display name", self.name)
        self._ssh_rows = []
        for label, widget in (
            ("Host", self.host),
            ("SSH port", self.port),
            ("SSH user", self.user),
        ):
            form.addRow(label, widget)
            self._ssh_rows.append(widget)
        key_widget = QWidget()
        key_widget.setLayout(key_row)
        key_row.setContentsMargins(0, 0, 0, 0)
        form.addRow("Private key file", key_widget)
        self._ssh_rows.append(key_widget)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(self.error)
        layout.addWidget(buttons)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self._kind_changed()
        self.resize(520, 0)

    def _kind_changed(self) -> None:
        remote = MachineKind(self.kind.currentData()) is MachineKind.SSH
        for w in self._ssh_rows:
            w.setEnabled(remote)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose private key", "~/.ssh")
        if path:
            self.key.setText(path)

    def build(self) -> Machine:
        kind = MachineKind(self.kind.currentData())
        m = Machine(name=self.name.text().strip(), kind=kind, id=self.machine.id)
        if kind is MachineKind.SSH:
            m.host = self.host.text().strip()
            m.port = self.port.value() or None
            m.user = self.user.text().strip()
            m.key_path = self.key.text().strip()
        if not m.name and m.host:
            m.name = m.host
        return m

    def _save(self) -> None:
        try:
            machine = self.build()
            machine.validate()
        except ConfigError as exc:
            self.error.setText(str(exc))
            return
        self.machine = machine
        self.accept()


class ManageMachinesDialog(QDialog):
    """Add, edit, remove machines (FR-MACH-03). Returns the new list in ``machines``."""

    def __init__(self, machines: list[Machine], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Manage machines")
        self.machines = [copy.copy(m) for m in machines]
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _i: self._edit())
        add, edit, remove = QPushButton("Add…"), QPushButton("Edit…"), QPushButton("Remove")
        add.clicked.connect(self._add)
        edit.clicked.connect(self._edit)
        remove.clicked.connect(self._remove)
        side = QVBoxLayout()
        for b in (add, edit, remove):
            side.addWidget(b)
        side.addStretch(1)
        body = QHBoxLayout()
        body.addWidget(self.list, 1)
        body.addLayout(side)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(body)
        layout.addWidget(buttons)
        self._refresh()
        self.resize(520, 360)

    def _refresh(self) -> None:
        self.list.clear()
        for m in self.machines:
            label = m.name if m.kind is MachineKind.LOCAL else f"{m.name}  ({m.host})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, m.id)
            self.list.addItem(item)

    def _has_local(self, except_id: str | None = None) -> bool:
        return any(m.kind is MachineKind.LOCAL and m.id != except_id for m in self.machines)

    def _add(self) -> None:
        dlg = MachineDialog(allow_local=not self._has_local(), parent=self)
        if dlg.exec():
            self.machines.append(dlg.machine)
            self._refresh()

    def _edit(self) -> None:
        row = self.list.currentRow()
        if row < 0:
            return
        current = self.machines[row]
        dlg = MachineDialog(current, allow_local=not self._has_local(current.id), parent=self)
        if dlg.exec():
            self.machines[row] = dlg.machine
            self._refresh()

    def _remove(self) -> None:
        row = self.list.currentRow()
        if row < 0:
            return
        m = self.machines[row]
        answer = QMessageBox.question(
            self,
            "Remove machine",
            f"Remove {m.name} from ssh-panel? Nothing changes on the machine itself.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            del self.machines[row]
            self._refresh()


def review_host_key(parent, machine: Machine, status: MachineStatus) -> bool:
    """Show a host fingerprint. Returns True only if the user explicitly accepts it."""
    if status.action == "host_key_changed":
        QMessageBox.critical(parent, "Host key changed", status.message)
        return False
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Unknown host")
    box.setText(f"<b>{machine.name}</b> has not been connected to before.")
    box.setInformativeText(
        f"{status.key_type} key fingerprint:<br><code>{status.fingerprint}</code><br><br>"
        "Only accept it if it matches the machine's real key. On the machine itself you can "
        "check with:<br><code>ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub</code><br><br>"
        "Accepting adds the key to your ~/.ssh/known_hosts."
    )
    accept = box.addButton("Accept and connect", QMessageBox.ButtonRole.AcceptRole)
    box.addButton(QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    box.exec()
    return box.clickedButton() is accept


def ask_passphrase(parent, machine: Machine) -> str | None:
    """Ask for a key passphrase. It is passed to the connection in memory and never saved."""
    text, ok = QInputDialog.getText(
        parent, "Key passphrase",
        f"Passphrase for the SSH key used by {machine.name}\n"
        f"({machine.key_path or 'default key'}). It is kept in memory only.\n"
        "Tip: add the key to your SSH agent (ssh-add) to avoid this prompt.",
        QLineEdit.EchoMode.Password,
    )  # fmt: skip
    return text if ok and text else None


SSH_GUIDE_HTML = """
<h2>Setting up SSH key access</h2>
<p>ssh-panel connects with SSH keys only. It never asks for or stores passwords. It uses
your normal <code>~/.ssh/config</code>, SSH agent, and <code>~/.ssh/known_hosts</code>,
so a machine that works with <code>ssh myalias</code> works in ssh-panel as
<code>myalias</code>.</p>

<h3>1. Create a key (once, on this computer)</h3>
<pre>ssh-keygen -t ed25519</pre>
<p>Press Enter for the default location. A passphrase is recommended; load the key into
your agent with <code>ssh-add</code> so you only type it once per login.</p>

<h3>2. Copy the public key to the machine</h3>
<pre>ssh-copy-id user@machine</pre>
<p>This asks for the machine's password once and adds your key to
<code>~/.ssh/authorized_keys</code> there.</p>

<h3>3. Check permissions (on the remote machine)</h3>
<pre>chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys</pre>
<p>And on this computer: <code>chmod 600 ~/.ssh/id_ed25519</code>.</p>

<h3>4. Verify passwordless access</h3>
<pre>ssh -o BatchMode=yes user@machine true &amp;&amp; echo OK</pre>
<p>If this prints OK, ssh-panel will connect too.</p>

<h3>Optional: an alias in ~/.ssh/config</h3>
<pre>Host server
    HostName 192.168.1.10
    User me
    IdentityFile ~/.ssh/id_ed25519</pre>
<p>Then add a machine in ssh-panel with Host <code>server</code> and leave the other fields
empty.</p>

<h3>Troubleshooting</h3>
<ul>
<li><b>Permission denied:</b> the key is not in the machine's authorized_keys, the wrong
user is used, or permissions are too open (step 3). Try <code>ssh -v user@machine</code>.</li>
<li><b>Unknown host:</b> ssh-panel shows the fingerprint and asks you to accept it.
Compare it with <code>ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub</code> on the
machine.</li>
<li><b>Host key changed:</b> ssh-panel refuses to connect. If the machine was reinstalled,
remove the old key with <code>ssh-keygen -R host</code> and connect again; otherwise treat
it as a possible attack.</li>
<li><b>Connection refused / timed out:</b> check that the machine is on, that sshd runs
(<code>systemctl status ssh</code>), and the port and firewall.</li>
<li><b>Passphrase prompts:</b> run <code>ssh-add</code> so the agent holds the key.</li>
</ul>
"""


class SshGuideDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("SSH setup guide")
        view = QTextBrowser()
        view.setHtml(SSH_GUIDE_HTML)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(view)
        layout.addWidget(buttons)
        self.resize(640, 640)
