"""The Local tab's files: the launch folder, one folder's listing as rows, and deleting one file."""

from __future__ import annotations

import hashlib
import os
import stat
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from src.entries import Entry
from src.plat import IS_WINDOWS
from src.strings import text

LOCAL_PREFIX = "local-"
FOLDER_PREFIX = "__dir__"
VIDEO_EXTS = frozenset({".mp4", ".m4v", ".mkv", ".webm", ".avi", ".mov", ".mpg", ".mpeg", ".ts", ".m2ts", ".wmv",
                        ".flv", ".3gp", ".ogv"})
AUDIO_EXTS = frozenset({".mp3", ".m4a", ".opus", ".ogg", ".oga", ".flac", ".wav", ".aac", ".wma", ".aiff", ".aif",
                        ".ape", ".mka", ".alac"})
_WINDOWS_HIDDEN = 0x2
_TS_PACKET = 188
_TS_SYNC = 0x47
_WALK_MAX_ENTRIES = 20_000
_WALK_MAX_DEPTH = 8
_WALK_BATCH = 500

_launch_dir: Path | None = None
_opened_dir = False


def capture_launch_dir(directory: str | None = None) -> None:
    """Remember ``directory``, else the folder TermTube was started in (the home folder when that folder is gone).

    ``ValueError`` with a line for the user when ``directory`` cannot be listed.
    """
    global _launch_dir, _opened_dir
    if directory is not None:
        _launch_dir = _listable_dir(directory)
    else:
        try:
            _launch_dir = Path(os.getcwd())
        except OSError:
            _launch_dir = Path.home()
    _opened_dir = directory is not None


def _listable_dir(directory: str) -> Path:
    path = os.path.abspath(os.path.expanduser(directory))
    try:
        with os.scandir(path):
            pass
    except OSError as exc:
        raise ValueError(text("local_files.cannot_open", path=clean(path), reason=exc.strerror or str(exc))) from exc
    return Path(path)


def launch_dir() -> Path:
    if _launch_dir is None:
        capture_launch_dir()
    return _launch_dir


def opened_dir() -> bool:
    """True when the user named the folder, so the app opens on the Local tab."""
    return _opened_dir


def is_local_id(vid: str | None) -> bool:
    """True for the id of a file row: such an id must never reach YouTube, SponsorBlock or a thumbnail host."""
    return bool(vid) and vid.startswith(LOCAL_PREFIX)


def encodable(path: str) -> bool:
    """False for a name with undecodable bytes (Linux surrogates): it cannot be stored as JSON or passed on safely."""
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _digest(*parts: object) -> str:
    raw = "\0".join(str(p) for p in parts).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:20]


def clean(name: str) -> str:
    """Text as one terminal-safe line: control characters (newlines, escapes) become spaces."""
    return "".join(c if c.isprintable() else " " for c in name)


def folder_row(path: str, title: str) -> Entry:
    return {"id": FOLDER_PREFIX + _digest(path), "title": clean(title), "_is_folder": True, "_local_path": path}


def _is_mpeg_ts(path: str) -> bool:
    """`.ts` is also TypeScript: MPEG-TS has the sync byte 0x47 at the start of its first two 188-byte packets."""
    try:
        with open(path, "rb") as f:
            head = f.read(_TS_PACKET + 1)
    except OSError:
        return False
    return len(head) > _TS_PACKET and head[0] == head[_TS_PACKET] == _TS_SYNC


def _kind(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ts":
        return "video" if _is_mpeg_ts(path) else ""
    return "video" if ext in VIDEO_EXTS else "audio" if ext in AUDIO_EXTS else ""


def _hidden(child: os.DirEntry) -> bool:
    if child.name.startswith("."):
        return True
    return IS_WINDOWS and bool(child.stat(follow_symlinks=False).st_file_attributes & _WINDOWS_HIDDEN)


def _file_id(path: str, st: os.stat_result) -> str:
    return LOCAL_PREFIX + _digest(path, st.st_size, st.st_mtime_ns)


def file_row_id(path: str) -> str | None:
    """The id the listing gives the file at ``path`` (to land on it after a search); None when it cannot be read."""
    try:
        return _file_id(path, os.stat(path))
    except OSError:
        return None


def _file_row(child: os.DirEntry, kind: str) -> Entry:
    st = child.stat()
    return {"id": _file_id(child.path, st), "title": clean(child.name),
            "_local_path": child.path, "_local_type": kind, "_size": st.st_size, "_mtime_ns": st.st_mtime_ns}


@dataclass
class Listing:
    """One folder: rows to show (the parent first), and why the folder could not be read, if it could not."""

    entries: list[Entry] = field(default_factory=list)
    error: str = ""


def _sort_child(child: os.DirEntry, folders: list[Entry], files: list[Entry], show_hidden: bool) -> None:
    """File the child under folders or media; anything unreadable, not media, or hidden (unless shown) is skipped."""
    try:
        if (_hidden(child) and not show_hidden) or not encodable(child.path):
            return
        if child.is_dir():
            folders.append(folder_row(child.path, child.name))
        elif child.is_file() and (kind := _kind(child.path)):
            files.append(_file_row(child, kind))
    except OSError:
        pass


def _read(folder: str, cancelled: Callable[[], bool], show_hidden: bool) -> tuple[list[Entry], list[Entry]]:
    folders: list[Entry] = []
    files: list[Entry] = []
    with os.scandir(folder) as children:
        for child in children:
            if cancelled():
                break
            _sort_child(child, folders, files, show_hidden)
    return folders, files


def _title_key(entry: Entry) -> str:
    return entry["title"].casefold()


def list_folder(
    folder: str | Path, cancelled: Callable[[], bool] = lambda: False, show_hidden: bool = False
) -> Listing:
    """Rows for ``folder``: `..` (unless it is a root), its folders, then its media files, each sorted by name.

    Hidden entries (the ``local_show_hidden`` setting) are left out unless ``show_hidden``.

    One level only; symlinks are followed for reading, so a link loop is just another folder row.
    """
    path = os.path.abspath(folder)
    listing = Listing()
    parent = os.path.dirname(path)
    if parent != path:
        listing.entries.append({**folder_row(parent, ".."), "_is_parent": True})
    try:
        folders, files = _read(path, cancelled, show_hidden)
    except OSError as exc:
        listing.error = text("local_files.unreadable", reason=exc.strerror or str(exc))
        return listing
    listing.entries += sorted(folders, key=_title_key) + sorted(files, key=_title_key)
    return listing


WalkRow = tuple[str, str, bool]  # relative path (terminal-safe), absolute path, is a folder


def _walk_row(child: os.DirEntry, prefix: str, show_hidden: bool) -> WalkRow | None:
    """The walk row of a folder or media file; None for anything hidden (unless shown), unreadable or not media."""
    try:
        if (_hidden(child) and not show_hidden) or not encodable(child.path):
            return None
        is_folder = child.is_dir()
        if is_folder or (child.is_file() and _kind(child.path)):
            return prefix + clean(child.name), child.path, is_folder
    except OSError:
        pass
    return None


def _scan(folder: str, prefix: str, show_hidden: bool) -> tuple[list[tuple[WalkRow, bool]], list[WalkRow]]:
    """One folder's sub-folders (each with whether it is a symlink) and media files, as walk rows, sorted by name."""
    folders: list[tuple[WalkRow, bool]] = []
    files: list[WalkRow] = []
    with os.scandir(folder) as children:
        for child in sorted(children, key=lambda c: c.name.casefold()):
            row = _walk_row(child, prefix, show_hidden)
            if row is None:
                continue
            if row[2]:
                folders.append((row, child.is_symlink()))
            else:
                files.append(row)
    return folders, files


def walk(
    root: str | Path, show_hidden: bool = False, cancelled: Callable[[], bool] = lambda: False,
    on_batch: Callable[[list[WalkRow]], None] = lambda _rows: None,
) -> bool:
    """Breadth-first listing of the folders and media files under ``root``, handed to ``on_batch`` in batches.

    A symlinked folder is listed but not entered, so a link loop ends. True when a cap (entries or depth) left
    something unsearched.
    """
    queue = deque([(os.path.abspath(root), "", 0)])
    batch: list[WalkRow] = []
    count = 0
    full = deep = False
    while queue and not cancelled() and not full:
        folder, prefix, depth = queue.popleft()
        try:
            folders, files = _scan(folder, prefix, show_hidden)
        except OSError:
            continue
        for row in [r for r, _link in folders] + files:
            if count >= _WALK_MAX_ENTRIES:
                full = True
                break
            batch.append(row)
            count += 1
            if len(batch) >= _WALK_BATCH:
                on_batch(batch)
                batch = []
        for (rel, path, _folder), is_link in folders:
            if is_link:
                continue
            if depth + 1 > _WALK_MAX_DEPTH:
                deep = True
            else:
                queue.append((path, rel + "/", depth + 1))
    if batch:
        on_batch(batch)
    return full or deep


def folder_tracks(folder: str, show_hidden: bool = False) -> tuple[list[Entry], str]:
    """The media files directly inside ``folder``, for playing a folder row; the reason when there are none."""
    listing = list_folder(folder, show_hidden=show_hidden)
    tracks = [e for e in listing.entries if not e.get("_is_folder")]
    return tracks, listing.error or ("" if tracks else text("local_files.no_media"))


def delete_file(entry: Entry) -> str | None:
    """Delete the file of a file row; the reason it was left alone, or None when it is gone.

    Only a regular file whose size and mtime still match the listing, or a symlink (the link, never its target).
    """
    path = entry.get("_local_path")
    if not path or entry.get("_is_folder") or not is_local_id(entry.get("id")):
        return text("local_files.refuse_not_file")
    try:
        link = os.lstat(path)
        if not (stat.S_ISREG(link.st_mode) or stat.S_ISLNK(link.st_mode)):
            return text("local_files.refuse_not_file")
        target = os.stat(path) if stat.S_ISLNK(link.st_mode) else link
        if (target.st_size, target.st_mtime_ns) != (entry.get("_size"), entry.get("_mtime_ns")):
            return text("local_files.refuse_changed")
        os.unlink(path)
    except OSError as exc:
        return exc.strerror or str(exc)
    return None
