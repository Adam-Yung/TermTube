"""Paging state of one channel tab: the continuation token, the entry cap and the footer note. No Textual."""

from __future__ import annotations

from src.entries import Entry

MAX_ENTRIES = 200
LEAD = 40
"""Entries left to look at when the next page is fetched."""


class ChannelPager:
    """What a channel tab still has to fetch. The screen drives it from the UI thread only."""

    def __init__(self, cap: int = MAX_ENTRIES) -> None:
        self.cap = cap
        self.reset()

    def reset(self) -> None:
        self.token = ""
        self.loaded = 0
        self.fetching = False
        self._failed = False
        self._batch = 0
        self.total: int | None = None  # the playlist's own count, when its header said

    def start(self, count: int, token: str, total: int | None = None) -> None:
        """The first page arrived with ``count`` entries; ``total`` is the list's own length when it is known."""
        self.total = total
        self.loaded = count
        self._batch = count
        self.token = token if count < self.cap else ""

    def wants_more(self, entries_left: int, page_size: int) -> bool:
        """True to fetch ahead: little is left (two list pages at most), a next page exists, the last try worked."""
        near_end = entries_left <= max(LEAD, 2 * page_size)
        return bool(self.token) and not self.fetching and not self._failed and near_end

    def begin_fetch(self) -> str:
        self.fetching = True
        self._failed = False
        return self.token

    def finish(self, entries: list[Entry], token: str) -> list[Entry]:
        """A fetched page arrived: the entries that fit under the cap."""
        self.fetching = False
        entries = entries[: max(0, self.cap - self.loaded)]
        self.loaded += len(entries)
        self._batch = len(entries) or self._batch
        self.token = token if self.loaded < self.cap else ""
        return entries

    def fail(self) -> None:
        """The fetch failed: keep the token for the user to try again, and stop fetching ahead until they do."""
        self.fetching = False
        self._failed = True

    def note(self) -> str:
        """Footer text next to the page indicator."""
        if self.fetching:
            return f"loading {self._batch} more…"
        if self.loaded >= self.cap:
            if self.total and self.total > self.cap:
                return f"first {self.cap} of {self.total:,} shown"
            return f"first {self.cap} shown"
        return ""
