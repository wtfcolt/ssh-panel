"""Side-by-side local and remote file browsers for a machine's SFTP connection."""

from __future__ import annotations

import json
import posixpath
from functools import partial
from pathlib import Path

import asyncssh
from PySide6.QtCore import QDir, QEvent, QMimeData, Qt
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileSystemModel,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTreeView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ssh_panel.management import files
from ssh_panel.ui.format import human_bytes
from ssh_panel.ui.transfer_queue import TransferQueue

REMOTE_MIME = "application/x-ssh-panel-remote-files"
COPY = Qt.DropAction.CopyAction
FILE_TYPES = (asyncssh.FILEXFER_TYPE_REGULAR, asyncssh.FILEXFER_TYPE_SYMLINK)
FOLDER = asyncssh.FILEXFER_TYPE_DIRECTORY
ENTRY_TYPES = {
    FOLDER: "Folder",
    asyncssh.FILEXFER_TYPE_REGULAR: "File",
    asyncssh.FILEXFER_TYPE_SYMLINK: "Link",
}


class RemoteTree(QTreeWidget):
    def file_paths(self, items: list[QTreeWidgetItem]) -> list[str]:
        return [
            path
            for path, kind in (i.data(0, Qt.ItemDataRole.UserRole) for i in items)
            if kind in FILE_TYPES
        ]

    def file_mime_data(self) -> QMimeData:
        mime = QMimeData()
        paths = self.file_paths(self.selectedItems())
        if paths:
            mime.setData(REMOTE_MIME, json.dumps(paths).encode())
        return mime

    def startDrag(self, _actions) -> None:  # noqa: N802
        mime = self.file_mime_data()
        if mime.hasFormat(REMOTE_MIME):
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.exec(COPY)


class LocalTree(QTreeView):
    def selected_files(self) -> list:
        model = self.model()
        return [
            index
            for index in self.selectionModel().selectedRows(0)
            if model.fileInfo(index).isFile()
        ]

    def startDrag(self, _actions) -> None:  # noqa: N802
        files = self.selected_files()
        if files:
            drag = QDrag(self)
            drag.setMimeData(self.model().mimeData(files))
            drag.exec(COPY)


class FilesView(QWidget):
    def __init__(self, machine_id: str, monitor, parent=None) -> None:
        super().__init__(parent)
        self.machine_id = machine_id
        self.monitor = monitor
        self.local_directory: Path | None = None
        self.remote_directory: str | None = None
        self._listing: int | None = None
        self._online = False
        self._reload_remote = False
        monitor.sftp_done.connect(self._on_directory)

        self.local_path = QLineEdit()
        self.local_path.setAccessibleName("Local directory")
        self.local_path.returnPressed.connect(self._open_typed_local)
        self.local_up = QPushButton("..")
        self.local_up.setToolTip("Parent directory on this computer")
        self.local_up.clicked.connect(self._up_local)
        self.local_tree = LocalTree()
        self.local_model = QFileSystemModel(self.local_tree)
        self.local_model.setFilter(
            QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot | QDir.Filter.Hidden
        )
        self.local_tree.setModel(self.local_model)
        self.local_tree.setRootIsDecorated(False)
        self.local_tree.setItemsExpandable(False)
        self.local_tree.setSortingEnabled(True)
        self.local_tree.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.local_tree.setColumnHidden(2, True)  # type
        self.local_tree.setColumnHidden(3, True)  # modified
        self.local_tree.doubleClicked.connect(self._open_local_item)
        self.local_tree.selectionModel().selectionChanged.connect(self._update_controls)
        self.local_status = self._status_label()
        self.upload_button = QPushButton("Upload selected →")
        self.upload_button.clicked.connect(self._upload_selection)

        self.remote_path = QLineEdit(".")
        self.remote_path.setAccessibleName("Remote directory")
        self.remote_path.returnPressed.connect(self._open_typed_remote)
        self.remote_up = QPushButton("..")
        self.remote_up.setToolTip("Parent directory on the remote machine")
        self.remote_up.clicked.connect(self._up_remote)
        self.remote_refresh = QPushButton("Refresh")
        self.remote_refresh.clicked.connect(lambda: self._browse(self.remote_directory or "."))
        self.remote_tree = RemoteTree()
        self.remote_tree.setHeaderLabels(["Name", "Size", "Type"])
        self.remote_tree.setRootIsDecorated(False)
        self.remote_tree.itemDoubleClicked.connect(self._open_remote_item)
        self.remote_tree.itemSelectionChanged.connect(self._update_controls)
        self.remote_status = self._status_label()
        self.remote_status.setText("Waiting for SSH connection.")
        self.download_button = QPushButton("← Download selected")
        self.download_button.clicked.connect(self._download_selection)

        for tree, name in ((self.local_tree, "Local files"), (self.remote_tree, "Remote files")):
            tree.setAccessibleName(name)
            tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            tree.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
            tree.setDefaultDropAction(COPY)
            tree.setColumnWidth(0, 220)
            tree.viewport().installEventFilter(self)

        browsers = QSplitter(Qt.Orientation.Horizontal)
        browsers.addWidget(
            self._pane(
                "Local",
                self.local_up,
                self.local_path,
                self.local_tree,
                self.local_status,
                self.upload_button,
            )
        )
        browsers.addWidget(
            self._pane(
                "Remote",
                self.remote_up,
                self.remote_path,
                self.remote_tree,
                self.remote_status,
                self.download_button,
                self.remote_refresh,
            )
        )
        browsers.setSizes([1, 1])
        self.queue = TransferQueue(machine_id, monitor)
        self.queue.uploaded.connect(self._on_uploaded)
        self.queue.settled.connect(self._refresh_after_uploads)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(browsers)
        splitter.addWidget(self.queue)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        splitter.setChildrenCollapsible(False)
        layout = QVBoxLayout(self)
        layout.addWidget(splitter)
        self._update_controls()

    @staticmethod
    def _status_label() -> QLabel:
        label = QLabel()
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        return label

    @staticmethod
    def _pane(title, up, path, tree, status, action, refresh=None) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QHBoxLayout()
        header.addWidget(up)
        header.addWidget(path, 1)
        if refresh is not None:
            header.addWidget(refresh)
        actions = QHBoxLayout()
        actions.addWidget(status, 1)
        actions.addWidget(action)
        layout.addWidget(QLabel(title))
        layout.addLayout(header)
        layout.addWidget(tree, 1)
        layout.addLayout(actions)
        return panel

    def set_online(self, online: bool) -> None:
        if self._online == online:
            return
        self._online = online
        if not online:
            self.remote_status.setText("Waiting for SSH connection.")
        else:
            self._reload_remote = True
            if self.isVisible():
                self._browse(self.remote_directory or ".")
        self.queue.set_online(online)
        self._update_controls()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self.local_directory is None:
            self._browse_local(Path.home())
        if self._online and (self.remote_directory is None or self._reload_remote):
            self._browse(self.remote_directory or ".")

    def _browse_local(self, path: Path) -> None:
        try:
            path = path.expanduser().resolve()
            if not path.is_dir():
                raise NotADirectoryError(f"{path} is not a directory")
        except (OSError, RuntimeError) as exc:
            self.local_status.setText(str(exc))
            return
        self.local_directory = path
        self.local_tree.setRootIndex(self.local_model.setRootPath(str(path)))
        self.local_path.setText(str(path))
        self.local_status.clear()
        self._update_controls()

    def _open_typed_local(self) -> None:
        self._browse_local((self.local_directory or Path.home()) / self.local_path.text())

    def _up_local(self) -> None:
        if self.local_directory is not None:
            self._browse_local(self.local_directory.parent)

    def _open_local_item(self, index) -> None:
        info = self.local_model.fileInfo(index)
        if info.isDir():
            self._browse_local(Path(info.absoluteFilePath()))
        elif info.isFile() and self._remote_ready:
            self._queue_uploads([Path(info.absoluteFilePath())], self.remote_directory)

    def _open_typed_remote(self) -> None:
        path = self.remote_path.text() or "."
        self._browse(posixpath.join(self.remote_directory or ".", path))

    def _up_remote(self) -> None:
        if self.remote_directory is not None:
            self._browse(posixpath.dirname(self.remote_directory))

    def _browse(self, path: str) -> None:
        if not self._online or self._listing is not None:
            return
        self._reload_remote = False
        self._listing = self.monitor.run_sftp(
            self.machine_id, partial(files.list_directory, path=path)
        )
        self.remote_status.setText("Reading directory…")
        self._update_controls()

    def _on_directory(self, request: int, machine_id: str, result) -> None:
        if request != self._listing or machine_id != self.machine_id:
            return
        self._listing = None
        if isinstance(result, files.Directory):
            self.remote_directory = result.path
            self.remote_path.setText(result.path)
            self.remote_tree.clear()
            items = []
            for entry in result.entries:
                kind = entry.attrs.type
                size = (
                    human_bytes(entry.attrs.size) if kind == asyncssh.FILEXFER_TYPE_REGULAR else ""
                )
                item = QTreeWidgetItem([entry.filename, size, ENTRY_TYPES.get(kind, "Other")])
                item.setData(
                    0, Qt.ItemDataRole.UserRole, (posixpath.join(result.path, entry.filename), kind)
                )
                items.append(item)
            self.remote_tree.addTopLevelItems(items)
            self.remote_status.setText("" if items else "Directory is empty.")
        else:
            self.remote_status.setText(str(result))
        self._update_controls()
        if not self.queue.busy:
            self._refresh_after_uploads()

    def _open_remote_item(self, item, _column: int) -> None:
        path, kind = item.data(0, Qt.ItemDataRole.UserRole)
        if kind == FOLDER:
            self._browse(path)
        elif kind in FILE_TYPES and self.local_directory is not None and self._remote_ready:
            self._queue_downloads([path], self.local_directory)

    @property
    def _remote_ready(self) -> bool:
        return self._online and self._listing is None and self.remote_directory is not None

    def _local_selection(self) -> list[Path]:
        return [
            Path(self.local_model.filePath(index)) for index in self.local_tree.selected_files()
        ]

    def _upload_selection(self) -> None:
        if self._remote_ready:
            self._queue_uploads(self._local_selection(), self.remote_directory)

    def _download_selection(self) -> None:
        if self._remote_ready and self.local_directory is not None:
            paths = self.remote_tree.file_paths(self.remote_tree.selectedItems())
            self._queue_downloads(paths, self.local_directory)

    def _queue_uploads(self, sources: list[Path], directory: str) -> None:
        for source in sources:
            self.queue.add(
                source.name,
                f"Local · {source.parent}",
                f"Remote · {directory}",
                partial(files.upload, source=source, directory=directory),
            )

    def _queue_downloads(self, sources: list[str], directory: Path) -> None:
        for source in sources:
            name = posixpath.basename(source)
            self.queue.add(
                name,
                f"Remote · {posixpath.dirname(source)}",
                f"Local · {directory}",
                partial(files.download, source=source, destination=directory / name),
            )

    def _on_uploaded(self) -> None:
        self._reload_remote = True

    def _refresh_after_uploads(self) -> None:
        if self._reload_remote and self.isVisible() and not self.remote_path.isModified():
            self._browse(self.remote_directory or ".")

    def _update_controls(self) -> None:
        remote_navigation = self._online and self._listing is None
        self.local_up.setEnabled(
            self.local_directory is not None and self.local_directory.parent != self.local_directory
        )
        self.remote_path.setEnabled(remote_navigation)
        self.remote_refresh.setEnabled(remote_navigation)
        self.remote_up.setEnabled(self._remote_ready and self.remote_directory != "/")
        self.remote_tree.setEnabled(remote_navigation)
        self.upload_button.setEnabled(self._remote_ready and bool(self._local_selection()))
        self.download_button.setEnabled(
            self._remote_ready
            and self.local_directory is not None
            and bool(self.remote_tree.file_paths(self.remote_tree.selectedItems()))
        )

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            if watched is self.local_tree.viewport():
                return self._remote_drop(event)
            if watched is self.remote_tree.viewport():
                return self._local_drop(event)
        return super().eventFilter(watched, event)

    def _accept_copy(self, event, valid: bool) -> bool:
        if valid and event.possibleActions() & COPY:
            event.setDropAction(COPY)
            event.accept()
            return True
        event.ignore()
        return False

    def _local_drop(self, event) -> bool:
        sources = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        valid = self._remote_ready and bool(sources)
        if event.type() == QEvent.Type.Drop:
            sources = [path for path in sources if path.is_file()]
            if self._accept_copy(event, valid and bool(sources)):
                directory = self.remote_directory
                item = self.remote_tree.itemAt(event.position().toPoint())
                if item is not None:
                    path, kind = item.data(0, Qt.ItemDataRole.UserRole)
                    if kind == FOLDER:
                        directory = path
                self._queue_uploads(sources, directory)
        else:
            self._accept_copy(event, valid)
        return True

    def _remote_drop(self, event) -> bool:
        valid = (
            self._remote_ready
            and self.local_directory is not None
            and event.source() is self.remote_tree
            and event.mimeData().hasFormat(REMOTE_MIME)
        )
        if self._accept_copy(event, valid) and event.type() == QEvent.Type.Drop:
            directory = self.local_directory
            index = self.local_tree.indexAt(event.position().toPoint())
            if index.isValid() and self.local_model.isDir(index):
                directory = Path(self.local_model.filePath(index))
            paths = json.loads(bytes(event.mimeData().data(REMOTE_MIME)))
            self._queue_downloads(paths, directory)
        return True
