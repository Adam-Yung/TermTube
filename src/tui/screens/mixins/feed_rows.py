"""Account feed row labels."""

from __future__ import annotations

from src.entries import Entry


def tag_yt(entries: list[Entry]) -> list[Entry]:
    """Copies of account rows marked `_yt` (they show the YT badge); the cached originals stay untouched."""
    return [{**e, "_yt": True} for e in entries]
