"""A framed box of words about the selected video that scrolls when they do not fit."""

from __future__ import annotations

from textual.containers import VerticalScroll
from textual.content import Content
from textual.message import Message
from textual.widgets import Static

from src.tui import keymap


class InfoBox(VerticalScroll):
    """Sized by the stylesheet, filled by the panel. ``Tab`` reaches it only while there is more to see."""

    BINDINGS = keymap.INFO_BOX
    OWNS_NAV_KEYS = True
    ALLOW_SELECT = False

    class NearEnd(Message):
        """The user has scrolled to within a box's height of the end."""

        def __init__(self, box: InfoBox) -> None:
            super().__init__()
            self.box = box

    def watch_scroll_y(self, old: float, new: float) -> None:
        super().watch_scroll_y(old, new)
        if new > old and new >= self.max_scroll_y - self.size.height:
            self.post_message(self.NearEnd(self))

    def compose(self):
        yield Static("", classes="info-text", markup=True)

    @property
    def content(self) -> Content:
        return self.query_one(Static).content

    @property
    def text_width(self) -> int:
        """Cells for a line: the scrollbar's gutter is always kept, so it appearing rewraps nothing."""
        return self.scrollable_content_region.width

    @property
    def has_more(self) -> bool:
        return self.display and self.max_scroll_y > 0

    def show(self, markup: str) -> None:
        self.query_one(Static).update(markup)

    def on_resize(self) -> None:
        self.parent.paint()

    def on_focus(self) -> None:
        """A click on a box that cannot move must not take the keys. Asked now: a kept measure can be old."""
        if not self.has_more:
            self.action_leave()

    def action_leave(self) -> None:
        self.screen.focus_videos()

    def action_stay(self) -> None:
        """``l`` must not move the cards while the box is being read."""
