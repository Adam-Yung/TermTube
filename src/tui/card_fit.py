"""How many cards fit a box, and where each one goes. No Textual."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache
from math import log2
from typing import NamedTuple, TypeVar

from src.tui.pagination import Page

PER_ROW = {"comfortable": 3, "compact": 4}
"""Videos in a row for each card size; a window too narrow for that many shows fewer."""
MIN_WIDTH = 22
CAPTION, SHORT_CAPTION = 3, 2
"""Text lines under a picture: two of title and one of channel and age; a low card has one line of title."""
SHORT_BELOW = 9
"""Cards with fewer rows than this may take the short caption."""
MIN_PICTURE = 3
PICTURE_ASPECT = 9 / 32
"""Rows per column of a 16:9 picture, a cell being twice as high as wide."""
TILE_WIDTH, TILE_HEIGHT = 40, 5

T = TypeVar("T")


class CardFit(NamedTuple):
    """A grid of cards: column i spans ``xs[i]`` to ``xs[i + 1]``, rows likewise. The outer edges are the box."""

    tiles: bool
    caption: int
    xs: tuple[int, ...]
    ys: tuple[int, ...]

    @property
    def cols(self) -> int:
        return len(self.xs) - 1

    @property
    def rows(self) -> int:
        return len(self.ys) - 1

    @property
    def capacity(self) -> int:
        return self.cols * self.rows

    def cell(self, index: int) -> tuple[int, int, int, int]:
        """x, y, width and height of a card, with the one-cell margin on each side."""
        row, col = divmod(index, self.cols)
        return self.xs[col], self.ys[row], self.xs[col + 1] - self.xs[col], self.ys[row + 1] - self.ys[row]

    def picture(self, index: int) -> tuple[int, int]:
        """Columns and rows of a card's picture, which starts one cell in from the card's left edge."""
        _, _, width, height = self.cell(index)
        if self.tiles:
            rows = max(1, self.ys[-1] // self.rows - 1)  # alike in all rows, though some are a cell higher
            return min(2 * rows, max(1, width // 2)), rows
        rows = height - self.caption
        spare = rows > (width - 2) * PICTURE_ASPECT + 1
        return max(1, width - 2), max(1, rows - spare)

    def index_at(self, x: int, y: int) -> int:
        col = next((c for c in range(self.cols) if x < self.xs[c + 1]), self.cols - 1)
        row = next((r for r in range(self.rows) if y < self.ys[r + 1]), self.rows - 1)
        return row * self.cols + col


def _edges(total: int, parts: int) -> tuple[int, ...]:
    return tuple(i * total // parts for i in range(parts + 1))


def _score(width: int, height: int, cols: int, rows: int, caption: int) -> float:
    """How good this many rows look: little of the pictures cropped, many of them."""
    picture = height / rows - caption
    if picture < MIN_PICTURE:
        return float("-inf")
    ideal = (width / cols - 2) * PICTURE_ASPECT
    shown = min(picture / ideal, ideal / picture)
    return shown + 0.1 * log2(rows) - 0.15 * (rows == 1) - 0.12 * (caption < CAPTION)


def _candidates(height: int) -> Iterable[tuple[int, int]]:
    for rows in range(1, max(1, height // (MIN_PICTURE + SHORT_CAPTION)) + 1):
        yield rows, CAPTION
        if height / rows < SHORT_BELOW:
            yield rows, SHORT_CAPTION


@lru_cache(maxsize=64)
def fit_cards(width: int, height: int, tiles: bool = False, per_row: int = PER_ROW["comfortable"]) -> CardFit:
    """The best grid for a box, its cards stretched by at most a cell each so that they fill it exactly.

    ``per_row`` is how many cards stand beside each other where the box is wide enough.

    ``tiles`` is for channels and folders, which have no wide picture: short cards, picture left and text right.
    """
    width, height = max(width, 1), max(height, 1)
    if tiles:
        cols, rows, caption = max(1, round(width / TILE_WIDTH)), max(1, round(height / TILE_HEIGHT)), 0
    else:
        cols = max(1, min(per_row, width // MIN_WIDTH))
        rows, caption = max(_candidates(height), key=lambda found: _score(width, height, cols, *found))
    return CardFit(tiles, caption, _edges(width, cols), _edges(height, rows))


def cut_pages(entries: Sequence[T], size: int, group_by: Callable[[T], str] | None = None) -> list[Page]:
    """Pages of ``size`` entries. With ``group_by`` the first entry of a group, and of a page, carries its label."""
    labels = [group_by(entry) for entry in entries] if group_by else [None] * len(entries)
    pages = []
    for start in range(0, len(entries), size):
        shown = labels[start:start + size]
        headers = tuple(label if i == 0 or label != shown[i - 1] else None for i, label in enumerate(shown))
        pages.append(Page(start, (1,) * len(shown), headers))
    return pages
