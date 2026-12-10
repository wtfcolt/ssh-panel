"""Remote directory browser and single-file uploads and downloads."""

from __future__ import annotations

import posixpath
from functools import partial
from pathlib import Path

import asyncssh
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.management import files
from ssh_panel.ui.format import human_bytes

ENTRY_TYPES = {
    asyncssh.FILEXFER_TYPE_DIRECTORY: "Folder",
    asyncssh.FILEXFER_TYPE_REGULAR: "File",
    asyncssh.FILEXFER_TYPE_SYMLINK: "Link",
}


class FilesView(QWidget):
    def __init__(self, machine_id: str, monitor, parent=None) -> None:
        super().__init__(parent)
        self.machine_id = machine_id
        self.monitor = monitor
        self.directory: str | None = None
        self._request_id: int | None = None
        self._opened = False
        self._online = False
        self._upload_notice = ""
        monitor.sftp_done.connect(self._finished)

        self.path = QLineEdit(".")
        self.path.setAccessibleName("Remote directory")
        self.path.returnPressed.connect(self.refresh)
        self.up = QPushButton("Up")
        self.up.clicked.connect(self._up)
        self.go = QPushButton("Go")
        self.go.clicked.connect(self.refresh)
        self.reload = QPushButton("Refresh")
        self.reload.clicked.connect(self._reload)
        path_bar = QHBoxLayout()
        path_bar.addWidget(QLabel("Remote directory"))
        path_bar.addWidget(self.path, 1)
        for button in (self.go, self.up, self.reload):
            path_bar.addWidget(button)

        self.entries = QTreeWidget()
        self.entries.setHeaderLabels(["Name", "Type", "Size"])
        self.entries.setRootIsDecorated(False)
        self.entries.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.entries.setColumnWidth(0, 340)
        self.entries.itemSelectionChanged.connect(self._update_controls)
        self.entries.itemActivated.connect(self._activate)
        self.upload_button = QPushButton("Upload file…")
        self.upload_button.clicked.connect(self._upload)
        self.download_button = QPushButton("Download file…")
        self.download_button.clicked.connect(self._download)
        actions = QHBoxLayout()
        actions.addWidget(self.upload_button)
        actions.addWidget(self.download_button)
        actions.addStretch()
        self.status = QLabel("Waiting for SSH connection.")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addLayout(path_bar)
        layout.addWidget(self.entries, 1)
        layout.addLayout(actions)
        layout.addWidget(self.status)
        self._update_controls()

    def set_online(self, online: bool) -> None:
        if self._online == online:
            return
        self._online = online
        self._update_controls()
        if self._request_id is None:
            self.status.setText("" if online else "Waiting for SSH connection.")
            self._load_on_show()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._load_on_show()

    def _load_on_show(self) -> None:
        if self.isVisible() and self._online and not self._opened:
            self._opened = True
            self.refresh()

    def refresh(self) -> None:
        self._browse(self.path.text() or ".")

    def _reload(self) -> None:
        self._browse(self.directory or ".")

    def _up(self) -> None:
        if self.directory:
            self._browse(posixpath.dirname(self.directory))

    def _browse(self, path: str) -> None:
        self._run(partial(files.list_directory, path=path), "Reading remote directory…")

    def _selected(self):
        items = self.entries.selectedItems()
        return items[0].data(0, Qt.ItemDataRole.UserRole) if items else None

    def _activate(self, item, _column: int) -> None:
        name, kind = item.data(0, Qt.ItemDataRole.UserRole)
        if kind == asyncssh.FILEXFER_TYPE_DIRECTORY:
            self._browse(posixpath.join(self.directory, name))

    def _upload(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Choose a file to upload")
        if name:
            source = Path(name)
            self._run(
                partial(files.upload, source=source, directory=self.directory),
                f"Uploading {source.name}…",
            )

    def _download(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        name, _ = entry
        target, _ = QFileDialog.getSaveFileName(
            self,
            "Save downloaded file",
            str(Path.home() / name),
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if target:
            source = posixpath.join(self.directory, name)
            self._run(
                partial(files.download, source=source, destination=Path(target)),
                f"Downloading {name}…",
            )

    def _run(self, operation, message: str) -> None:
        if self._online and self._request_id is None:
            self._request_id = self.monitor.run_sftp(self.machine_id, operation)
            self.status.setText(message)
            self._update_controls()

    def _update_controls(self) -> None:
        ready = self._online and self._request_id is None
        self.path.setEnabled(ready)
        self.go.setEnabled(ready)
        self.reload.setEnabled(ready)
        self.up.setEnabled(ready and bool(self.directory) and self.directory != "/")
        self.entries.setEnabled(ready)
        self.upload_button.setEnabled(ready and self.directory is not None)
        selected = self._selected()
        self.download_button.setEnabled(
            ready
            and selected is not None
            and selected[1]
            in (
                asyncssh.FILEXFER_TYPE_REGULAR,
                asyncssh.FILEXFER_TYPE_SYMLINK,
            )
        )

    def _finished(self, request_id: int, machine_id: str, result) -> None:
        if self._request_id != request_id or machine_id != self.machine_id:
            return
        self._request_id = None
        if isinstance(result, files.Directory):
            self.directory = result.path
            self.path.setText(result.path)
            self.entries.clear()
            items = []
            for entry in result.entries:
                kind = entry.attrs.type
                size = (
                    human_bytes(entry.attrs.size) if kind == asyncssh.FILEXFER_TYPE_REGULAR else ""
                )
                item = QTreeWidgetItem([entry.filename, ENTRY_TYPES.get(kind, "Other"), size])
                item.setData(0, Qt.ItemDataRole.UserRole, (entry.filename, kind))
                items.append(item)
            self.entries.addTopLevelItems(items)
            self.status.setText(self._upload_notice or ("Directory is empty." if not items else ""))
            self._upload_notice = ""
        elif isinstance(result, files.Transfer):
            action = "Uploaded" if result.uploaded else "Downloaded"
            self.status.setText(f"{action} {result.name}.")
            if result.uploaded:
                self._upload_notice = self.status.text()
                self._request_id = self.monitor.run_sftp(
                    self.machine_id, partial(files.list_directory, path=self.directory)
                )
        else:
            self.status.setText(f"{self._upload_notice} {result}".strip())
            self._upload_notice = ""
        self._update_controls()
