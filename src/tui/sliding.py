"""Where the window of a sliding list stands: line rows of Classic without pages, card rows of Modern. No Textual."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from src.tui.pagination import IDEAL_ROWS, TEXT_ROWS

_ROOMY_HEIGHT = 10
"""From here on the selected entry gets the blank lines it has on a page; below, each row counts."""


@dataclass(frozen=True)
class Frame:
    """The rows for one height: ``size`` entries of two lines, of which the selected one takes ``selected`` lines."""

    size: int
    selected: int

    @property
    def slot(self) -> int:
        """Entries above the selected one while the list moves past it: more is ahead than behind."""
        return (self.size - 1) * 2 // 5

    def height(self, place: int, selected: int) -> int:
        return self.selected if place == selected else TEXT_ROWS

    def first(self, at: int, place: int, count: int) -> int:
        """The first entry on screen with entry ``at`` at ``place``, moved so that no row stays blank at either end."""
        return max(0, min(at - place, count - self.size))

    def toward_slot(self, place: int) -> int:
        """One row closer to the slot: how a click elsewhere or a longer list is caught up with, a step at a time."""
        return place + (place < self.slot) - (place > self.slot)


@lru_cache(maxsize=8)
def frame_for(height: int) -> Frame:
    """The frame whose rows add up to exactly ``height``: an odd line goes to the selected entry."""
    height = max(height, 1)
    if height < 2 * TEXT_ROWS:
        return Frame(1, height)
    selected = (IDEAL_ROWS if height >= _ROOMY_HEIGHT else TEXT_ROWS) + height % 2
    return Frame(1 + (height - selected) // TEXT_ROWS, selected)


def first_row(row: int, first: int, shown: int, count: int) -> int:
    """The top row of a grid showing ``shown`` of ``count`` rows, moved from ``first`` for the selected ``row``.

    From three rows on the selection stays off the outer ones, below that it stays on top; the ends of the list win.
    """
    wanted = min(max(first, row - shown + 2), row - 1) if shown >= 3 else row
    return max(0, min(wanted, count - shown))


def thumb(first: int, size: int, count: int, height: int) -> tuple[int, int]:
    """First line and length of the rail's thumb; it touches an end only when the list does. Length 0: all is shown."""
    if count <= size or height < 3:
        return 0, 0
    length = max(1, min(height - 2, round(height * size / count)))
    last = count - size
    if first in (0, last):
        return (height - length if first else 0), length
    return max(1, min(height - length - 1, round((height - length) * first / last))), length
