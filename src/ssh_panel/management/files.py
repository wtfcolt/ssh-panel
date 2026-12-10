"""Single-file transfers over an authenticated SFTP session."""

from __future__ import annotations

import asyncio
import contextlib
import os
import posixpath
import tempfile
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import asyncssh


@dataclass(frozen=True)
class Directory:
    path: str
    entries: list[asyncssh.SFTPName]


@dataclass(frozen=True)
class Transfer:
    name: str
    uploaded: bool


async def list_directory(client: asyncssh.SFTPClient, path: str) -> Directory:
    async with asyncio.timeout(20):
        path = await client.realpath(path)
        entries = [
            entry
            async for entry in client.scandir(path)
            if entry.filename not in (".", "..") and "/" not in entry.filename
        ]
    entries.sort(
        key=lambda e: (e.attrs.type != asyncssh.FILEXFER_TYPE_DIRECTORY, e.filename.casefold())
    )
    return Directory(path, entries)


async def upload(client: asyncssh.SFTPClient, source: Path, directory: str) -> Transfer:
    if not source.is_file():
        raise ValueError("Choose a regular local file")
    destination = posixpath.join(directory, source.name)
    if await client.lexists(destination):
        raise FileExistsError(f"{destination} already exists")
    temporary = posixpath.join(directory, f".ssh-panel-{uuid4().hex}.part")
    try:
        await client.put(source, temporary)
        await client.rename(temporary, destination)
    except (Exception, asyncio.CancelledError):
        with contextlib.suppress(asyncssh.Error, OSError, TimeoutError):
            async with asyncio.timeout(2):
                await client.remove(temporary)
        raise
    return Transfer(source.name, uploaded=True)


async def download(client: asyncssh.SFTPClient, source: str, destination: Path) -> Transfer:
    if os.path.lexists(destination):
        raise FileExistsError(f"{destination} already exists")
    if not await client.isfile(source):
        raise ValueError("Choose a regular remote file")
    fd, temporary = tempfile.mkstemp(prefix=".ssh-panel-", suffix=".part", dir=destination.parent)
    os.close(fd)
    try:
        await client.get(source, temporary, follow_symlinks=True)
        # Publish only a complete file, and fail if another process created the destination.
        os.link(temporary, destination)
    finally:
        os.unlink(temporary)
    return Transfer(destination.name, uploaded=False)
