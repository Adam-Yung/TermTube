"""Reads a YouTube channel URL: the id it carries, and the URL without its tab."""

from __future__ import annotations

import re
from urllib.parse import urlparse

_ID = re.compile(r"UC[\w-]{22}")
_ID_PATH = re.compile(r"^/channel/(UC[\w-]{22})(?:/|$)")
_TAB_SUFFIX = re.compile(
    r"/(videos|shorts|streams|playlists|community|about|featured|membership|store)(/.*)?$",
    re.IGNORECASE,
)


def base_url(url: str) -> str:
    """``url`` without a trailing slash or channel-tab path."""
    return _TAB_SUFFIX.sub("", url.rstrip("/"))


def channel_id(url: str) -> str | None:
    """The ``UC…`` id when the URL carries it (``/channel/UC…``); handles and legacy names need a lookup."""
    match = _ID_PATH.match(urlparse(url.strip()).path)
    return match.group(1) if match else None


def is_channel_id(value: str) -> bool:
    return bool(_ID.fullmatch(value))
