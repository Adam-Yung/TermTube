"""The right edge of a list without pages: the panel's border line, thicker where the entries on screen are."""

from __future__ import annotations

from rich.segment import Segment
from rich.style import Style
from textual.events import Click
from textual.message import Message
from textual.strip import Strip
from textual.widget import Widget

from src.tui.sliding import thumb

_BACKGROUND = "#0f0f0f"
_LINE = Style(color="#2a2a2a", bgcolor=_BACKGROUND)


class PositionRail(Widget):
    """A one-cell column beside ``rows`` lines of entries, which begin ``top`` lines below its own first one."""

    DEFAULT_CSS = """
    PositionRail {
        dock: right;
        width: 1;
        height: 100%;
    }
    """

    class Jumped(Message):
        """A click: ``part`` is how far down the entries it was, from 0 to 1."""

        def __init__(self, part: float) -> None:
            super().__init__()
            self.part = part

    def __init__(self, *, top: int) -> None:
        super().__init__()
        self._top = top
        self._rows = 0
        self._thumb = (0, 0)

    def show(self, first: int, size: int, count: int, rows: int) -> None:
        shown = thumb(first, size, count, rows)
        if (rows, shown) != (self._rows, self._thumb):
            self._rows, self._thumb = rows, shown
            self.refresh()

    def render_line(self, y: int) -> Strip:
        start, length = self._thumb
        if start <= y - self._top < start + length:
            return Strip([Segment("┃", Style.from_color(self.styles.color.rich_color, _LINE.bgcolor))], 1)
        return Strip([Segment("│", _LINE)], 1)

    def on_click(self, event: Click) -> None:
        event.stop()
        line = event.y - self._top
        if self._thumb[1] and 0 <= line < self._rows:
            self.post_message(self.Jumped(line / (self._rows - 1)))
