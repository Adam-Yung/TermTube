"""The picture of one card, with its labels, as a widget of its own: moving the cursor never repaints it."""

from __future__ import annotations

from typing import NamedTuple

from rich.cells import cell_len
from rich.control import Control
from rich.segment import ControlType, Segment
from rich.style import Style
from textual.geometry import Region
from textual.strip import Strip
from textual.widget import Widget

from src.entries import Entry
from src.tui import card_text
from src.tui.card_art import EMPTY, Art, blank_lines
from src.tui.widgets.action_bar import accent_color

_CHIP_BG = "#101014"
_SIGN = Style(color="#777780", bgcolor=EMPTY)
_CONTROL = ((ControlType.CURSOR_FORWARD, 0),)
"""Marks a segment as an escape sequence, which takes no cells."""


class Chip(NamedTuple):
    """A label on a picture, on row ``y`` from column ``x`` on."""

    x: int
    y: int
    text: str
    style: Style


class Labels(NamedTuple):
    """What is written on a picture: marks and the day in the top left corner, the length in the lower right one."""

    top: str = ""
    bottom: str = ""

    def chips(self, cols: int, rows: int, accent: str) -> list[Chip]:
        """Those that fit; in a picture of one row the top one gives way."""
        top, bottom = (f" {label} " if label else "" for label in self)
        out = []
        if bottom and cell_len(bottom) <= cols:
            style = Style(color="#ffffff", bgcolor=_CHIP_BG, bold=True)
            out.append(Chip(cols - cell_len(bottom), rows - 1, bottom, style))
        if top and cell_len(top) <= cols and not (rows == 1 and out):
            out.append(Chip(0, 0, top, Style(color=_CHIP_BG, bgcolor=accent, bold=True)))
        return out


def _written(line: Strip, chip: Chip) -> Strip:
    end = chip.x + cell_len(chip.text)
    return Strip.join([line.crop(0, chip.x), Strip([Segment(chip.text, chip.style)]), line.crop(end)])


class CardPicture(Widget):
    """Draws an ``Art``, or a plain box with a sign while there is none. ``CardGrid`` places it."""

    ALLOW_SELECT = False
    DEFAULT_CSS = "CardPicture { position: absolute; width: 1; height: 1; }"

    def __init__(self) -> None:
        super().__init__()
        self._entry: Entry = {}
        self._labels = Labels()
        self._art: Art | None = None
        self._none = False
        self._covered = False

    def set_card(self, entry: Entry, labels: Labels) -> None:
        if (entry.get("id"), labels) != (self._entry.get("id"), self._labels):
            self.refresh()
        self._entry, self._labels = entry, labels

    def set_art(self, art: Art | None, *, none: bool = False) -> None:
        """``none``: there is no picture to wait for."""
        if art is not self._art or none != self._none:
            self._art, self._none = art, none
            self.refresh()

    def render_lines(self, crop: Region) -> list[Strip]:
        cols, rows = self.size
        art = self._art
        if art and (len(art.lines) != rows or art.lines[0].cell_length != cols):
            art = None  # made for the size before a resize
        chips = self._labels.chips(cols, rows, accent_color(self))
        lines = list(art.lines) if art else self._box(cols, rows)
        for chip in chips:
            lines[chip.y] = _written(lines[chip.y], chip)
        shown = [line.crop(crop.x, crop.right) for line in lines[crop.y:crop.bottom]]
        fits = art and art.sixel and (crop.x, crop.y, crop.width, crop.height) == (0, 0, cols, art.sixel_rows)
        if fits and self._may_paint():
            visible = [chip for chip in chips if chip.y < crop.height]
            shown[-1] = self._with_sixel(shown[-1], art.sixel, visible, crop.height)
        return shown

    def _box(self, cols: int, rows: int) -> list[Strip]:
        """The place of a picture: empty while it is on its way, with a sign when there is none."""
        lines = blank_lines(cols, rows)
        if sign := card_text.sign(self._entry, none=self._none):
            middle = Strip([Segment(" " * ((cols - cell_len(sign)) // 2) + sign, _SIGN)])
            lines[rows // 2] = middle.adjust_cell_length(cols, _SIGN)
        return lines

    def _may_paint(self) -> bool:
        """A sixel lies over whatever text is written before it: not under a dialog, nor where a notice overlaps."""
        if not self.screen.is_active:
            return False
        covered = any(toast.region.overlaps(self.region) for toast in self.screen.query("Toast"))
        if self._covered and not covered:  # only the notice's own cells are drawn now: paint the rest as well
            self.call_after_refresh(self.refresh)
        self._covered = covered
        return not covered

    def _with_sixel(self, line: Strip, sixel: str, chips: list[Chip], rows: int) -> Strip:
        """The last line, followed by the image over all lines, the labels again on top, and the cursor put back."""
        place = self.region
        parts = [Control.move_to(place.x, place.y).segment.text, sixel]
        for chip in chips:
            parts += [Control.move_to(place.x + chip.x, place.y + chip.y).segment.text, chip.style.render(chip.text)]
        parts.append(Control.move_to(place.right, place.y + rows - 1).segment.text)
        return Strip([*line, Segment("".join(parts), Style.null(), _CONTROL)], line.cell_length)
