"""How many cards fit a box, and where each one goes. No Textual."""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from typing import NamedTuple, TypeVar

from src.tui.pagination import Page

PER_ROW = {"comfortable": 3, "compact": 4}
"""Videos in a row for each card size; a window too narrow for that many shows fewer."""
MIN_WIDTH = 22
CAPTION, SHORT_CAPTION = 3, 2
"""Text lines under a picture: two of title and one of channel and age; one of title where that gains a row."""
PICTURE_ASPECT = 9 / 16
"""Height of a picture for its width, in pixels."""
HALF_BLOCK_CELL = (1, 2)
"""Width and height of a cell in the pixels of half-block art, and near enough those of any cell."""
TILE_WIDTH, TILE_HEIGHT = 40, 5

T = TypeVar("T")


class CardFit(NamedTuple):
    """A grid of cards: column i spans ``xs[i]`` to ``xs[i + 1]``, rows likewise.

    ``rows`` rows are whole. ``ys`` may go on by one more, which the bottom of the box cuts off.
    """

    tiles: bool
    caption: int
    xs: tuple[int, ...]
    ys: tuple[int, ...]
    rows: int
    art: tuple[int, int]
    """Columns and rows of a card's picture."""

    @property
    def cols(self) -> int:
        return len(self.xs) - 1

    @property
    def capacity(self) -> int:
        """Cards that are whole: what a screenful counts."""
        return self.cols * self.rows

    @property
    def drawn(self) -> int:
        """Cards on screen, the cut-off ones too."""
        return self.cols * (len(self.ys) - 1)

    def cell(self, index: int) -> tuple[int, int, int, int]:
        """x, y, width and height of a card, with the one-cell margin on each side."""
        row, col = divmod(index, self.cols)
        return self.xs[col], self.ys[row], self.xs[col + 1] - self.xs[col], self.ys[row + 1] - self.ys[row]

    def picture(self, index: int) -> tuple[int, int]:
        """Columns and rows of a card's picture, the same for every card."""
        return self.art

    def picture_at(self, index: int) -> tuple[int, int]:
        """Where the picture starts: one cell in from the card's edge, or centred where it is narrower than that."""
        x, y, width, _ = self.cell(index)
        return x + 1 + (0 if self.tiles else max(0, width - 2 - self.art[0]) // 2), y

    def index_at(self, x: int, y: int) -> int:
        col = next((c for c in range(self.cols) if x < self.xs[c + 1]), self.cols - 1)
        row = next((r for r in range(len(self.ys) - 1) if y < self.ys[r + 1]), len(self.ys) - 2)
        return row * self.cols + col


def _edges(total: int, parts: int) -> tuple[int, ...]:
    return tuple(i * total // parts for i in range(parts + 1))


def _tiles(width: int, height: int) -> CardFit:
    cols, rows = max(1, round(width / TILE_WIDTH)), max(1, round(height / TILE_HEIGHT))
    xs, ys = _edges(width, cols), _edges(height, rows)
    picture = max(1, height // rows - 1)
    narrowest = min(b - a for a, b in zip(xs, xs[1:], strict=False))
    return CardFit(True, 0, xs, ys, rows, (min(2 * picture, max(1, narrowest // 2)), picture))


@lru_cache(maxsize=64)
def fit_cards(
    width: int, height: int, tiles: bool = False, per_row: int = PER_ROW["comfortable"],
    cell: tuple[int, int] = HALF_BLOCK_CELL,
) -> CardFit:
    """The grid for a box: cards across the whole width, under each other at the height their 16:9 pictures give.

    ``per_row`` is how many cards stand beside each other where the box is wide enough, ``cell`` the size of a
    terminal cell in pixels.

    ``tiles`` is for channels and folders, which have no wide picture: short cards, picture left and text right,
    that fill the box exactly.
    """
    width, height = max(width, 1), max(height, 1)
    if tiles:
        return _tiles(width, height)
    cols = max(1, min(per_row, width // MIN_WIDTH))
    xs = _edges(width, cols)
    across = max(1, min(b - a for a, b in zip(xs, xs[1:], strict=False)) - 2)
    rows_per_column = cell[0] / cell[1] * PICTURE_ASPECT
    picture = max(1, round(across * rows_per_column))
    caption = SHORT_CAPTION if height // (picture + SHORT_CAPTION) > height // (picture + CAPTION) else CAPTION
    if picture + caption > height:  # not one whole card: a smaller picture, never a cut one
        caption = SHORT_CAPTION
        picture = max(1, height - caption)
        across = max(1, min(across, round(picture / rows_per_column)))
    card = picture + caption
    rows = max(1, height // card)
    drawn = rows + (height > rows * card)
    return CardFit(False, caption, xs, tuple(i * card for i in range(drawn + 1)), rows, (across, picture))


def cut_pages(entries: Sequence[T], size: int) -> list[Page]:
    """Screenfuls of ``size`` entries: what fetching ahead and the memory bound count in."""
    return [
        Page(start, (1,) * len(shown), (None,) * len(shown))
        for start in range(0, len(entries), size)
        for shown in [entries[start:start + size]]
    ]
