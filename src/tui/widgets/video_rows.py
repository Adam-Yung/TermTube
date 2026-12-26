"""The widgets a list mounts: entry rows, group headers and the click messages rows send the panel."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.content import Content
from textual.events import Click
from textual.message import Message
from textual.widgets import ListItem, ListView, Static

from src.entries import Entry
from src.tui.fmt import escape_markup
from src.tui.pagination import IDEAL_ROWS
from src.tui.widgets.action_bar import accent_color
from src.tui.widgets.row_markup import NO_LIMIT, row_markup


class _ItemClicked(Message):
    def __init__(self, entry: Entry) -> None:
        super().__init__()
        self.entry = entry


class _ItemDoubleClicked(Message):
    def __init__(self, entry: Entry) -> None:
        super().__init__()
        self.entry = entry


class HeaderListItem(ListItem):
    """A group label between rows (a day in History). Disabled, so the cursor never lands on it."""

    def __init__(self, label: str) -> None:
        super().__init__(disabled=True)
        self._label = label

    def compose(self) -> ComposeResult:
        yield Static(f"[bold #888888]{escape_markup(self._label)}[/bold #888888]", markup=True)


class _RowText(Static):
    """The text of a ``VideoListItem``, written for the size it has when it is drawn."""

    @property
    def visual(self) -> Content:
        return Content.from_markup(self.parent.markup(self.size.width, self.size.height))


class VideoListItem(ListItem):
    """One entry, ``height`` rows high whatever its text."""

    def __init__(self, entry: Entry, *, height: int = IDEAL_ROWS, marked: bool = False, playing: bool = False) -> None:
        super().__init__()
        self.entry = entry
        self.marked = marked
        self.playing = playing
        self.styles.height = height

    def set_marked(self, marked: bool) -> None:
        self.marked = marked
        self.refresh_markup()

    def refresh_markup(self) -> None:
        for row in self.query(_RowText):
            row.refresh()

    def compose(self) -> ComposeResult:
        yield _RowText()

    def markup(self, width: int = NO_LIMIT, height: int = IDEAL_ROWS) -> str:
        """The row's text for a box of ``width`` by ``height`` cells."""
        return row_markup(self.entry, accent_color(self), playing=self.playing, marked=self.marked,
                          width=width, height=height)

    def on_click(self, event: Click) -> None:
        event.stop()
        event.prevent_default()
        self.post_message(_ItemClicked(self.entry))

    def on_double_click(self, event: Click) -> None:
        event.stop()
        event.prevent_default()
        if isinstance(self.parent, ListView):
            self.parent.index = self.parent.children.index(self)
        self.post_message(_ItemDoubleClicked(self.entry))
