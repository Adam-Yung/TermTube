"""How many list entries fit a height, and the cut of a list into pages that fill it exactly. No Textual."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import accumulate
from typing import TypeVar

IDEAL_ROWS = 4
"""Two text lines with a blank one above and below."""
MIN_ROWS = 3
TEXT_ROWS = 2

T = TypeVar("T")


@dataclass(frozen=True)
class Page:
    """Entries ``start`` to ``stop`` of the list: the height of each and the header drawn above it, if any."""

    start: int
    heights: tuple[int, ...]
    headers: tuple[str | None, ...]

    @property
    def stop(self) -> int:
        return self.start + len(self.heights)


def _share(rows: int, count: int) -> tuple[int, ...]:
    """``rows`` cut into ``count`` heights that differ by one at most, the taller ones spread evenly."""
    return tuple(-(-(i + 1) * rows // count) + -i * rows // count for i in range(count))


def _best_count(height: int, headers: Callable[[int], int]) -> int:
    """The entry count whose height is closest to ``IDEAL_ROWS``; ``headers(n)`` rows go to the labels of ``n``."""
    best, best_gap = 1, abs(height - headers(1) - IDEAL_ROWS)
    count = 2
    while height - headers(count) >= count * MIN_ROWS:
        gap = abs((height - headers(count)) / count - IDEAL_ROWS)
        if gap < best_gap:
            best, best_gap = count, gap
        count += 1
    return best


def entry_heights(height: int) -> tuple[int, ...]:
    """The heights of a full page without headers; they add up to ``height`` (one entry at least)."""
    height = max(height, 1)
    return _share(height, _best_count(height, lambda _count: 0))


def paginate(entries: Sequence[T], height: int, group_by: Callable[[T], str] | None = None) -> list[Page]:
    """Cut ``entries`` into pages of ``height`` rows. Only the last may be short; its heights are a full page's.

    With ``group_by`` a one-row header stands above each entry whose label differs from the one before it, and above
    the first entry of every page. A height that cannot hold a header and two text lines drops the headers.
    """
    if group_by is None or height <= TEXT_ROWS:
        heights = entry_heights(height)
        size = len(heights)
        return [
            Page(start, heights[: len(entries) - start], (None,) * min(size, len(entries) - start))
            for start in range(0, len(entries), size)
        ]
    labels = [group_by(entry) for entry in entries]
    pages: list[Page] = []
    start = 0
    while start < len(labels):
        pages.append(_grouped_page(labels, start, height))
        start = pages[-1].stop
    return pages


def _grouped_page(labels: list[str], start: int, height: int) -> Page:
    """The page at ``start``. Past the end the last day is taken to go on, so a short page is not stretched."""
    window = labels[start:start + height]
    headers = tuple(
        label if i == 0 or label != window[i - 1] else None for i, label in enumerate(window)
    )
    counts = list(accumulate(header is not None for header in headers))
    count = _best_count(height, lambda n: counts[min(n, len(counts)) - 1])
    heights = _share(height - counts[min(count, len(counts)) - 1], count)
    return Page(start, heights[: len(window)], headers[:count])
