"""How many cards fit a box, and where each one goes. No Textual."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache
from math import log2
from typing import NamedTuple, TypeVar

from src.tui.pagination import Page

IDEAL_WIDTH = 30
"""The card width aimed at for compact cards: the most videos that still look right."""
COMFY_WIDTH, WIDEST_COMFY = 40, 48
"""Comfortable cards aim at a fifth of the window's width, kept between these."""
COMFY_FEWEST = 6
"""A window where comfortable cards would show fewer videos than this has no room for them: it gets compact ones."""
MIN_WIDTH, MAX_WIDTH = 22, 60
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


def _score(width: int, height: int, cols: int, rows: int, caption: int, ideal_width: float) -> float:
    """How good this grid looks: little of the pictures cropped, cards near the ideal width, many of them."""
    card, picture = width / cols, height / rows - caption
    if picture < MIN_PICTURE:
        return float("-inf")
    ideal = (card - 2) * PICTURE_ASPECT
    shown = min(picture / ideal, ideal / picture)
    # The wider the cards aimed at, the less a grid gains by squeezing more in.
    weight = 0.5 + (ideal_width - IDEAL_WIDTH) / 20
    return (shown - weight * abs(log2(card / ideal_width)) + 0.1 * log2(cols * rows)
            - 0.15 * (rows == 1) - 0.12 * (caption < CAPTION))


def _candidates(width: int, height: int) -> Iterable[tuple[int, int, int]]:
    fewest = max(1, -(-width // MAX_WIDTH))
    for cols in range(fewest, max(fewest, width // MIN_WIDTH) + 1):
        for rows in range(1, max(1, height // (MIN_PICTURE + SHORT_CAPTION)) + 1):
            yield cols, rows, CAPTION
            if height / rows < SHORT_BELOW:
                yield cols, rows, SHORT_CAPTION


def _best_grid(width: int, height: int, comfy_window: int) -> tuple[int, int, int]:
    """Columns, rows and caption lines of the grid that scores best."""
    if comfy_window:
        ideal = min(WIDEST_COMFY, max(COMFY_WIDTH, comfy_window / 5))
        grid = max(_candidates(width, height), key=lambda found: _score(width, height, *found, ideal))
        if grid[0] * grid[1] >= COMFY_FEWEST:
            return grid
    return max(_candidates(width, height), key=lambda found: _score(width, height, *found, IDEAL_WIDTH))


@lru_cache(maxsize=64)
def fit_cards(width: int, height: int, tiles: bool = False, comfy_window: int = 0) -> CardFit:
    """The best grid for a box, its cards stretched by at most a cell each so that they fill it exactly.

    ``comfy_window`` asks for comfortable cards and is the window's width, which the box may be narrower than.

    ``tiles`` is for channels and folders, which have no wide picture: short cards, picture left and text right.
    """
    width, height = max(width, 1), max(height, 1)
    if tiles:
        cols, rows, caption = max(1, round(width / TILE_WIDTH)), max(1, round(height / TILE_HEIGHT)), 0
    else:
        cols, rows, caption = _best_grid(width, height, comfy_window)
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
