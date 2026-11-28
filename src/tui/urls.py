"""YouTube page URLs, and what a player may be given for an entry. A local file's id never becomes a URL."""

from __future__ import annotations

from src.entries import Entry
from src.local_files import is_local_id


def watch_url(video_id: str) -> str:
    """The YouTube page of a video. Raises for a local file id: building its URL would send it to YouTube."""
    if is_local_id(video_id):
        raise ValueError("a local file has no YouTube page")
    return f"https://www.youtube.com/watch?v={video_id}"


def playback_target(entry: Entry) -> str | None:
    """The file on disk, else the YouTube page. None for a local file whose path is lost: nothing may be played."""
    if path := entry.get("_local_path"):
        return path
    vid = entry.get("id", "")
    return None if is_local_id(vid) else watch_url(vid)
