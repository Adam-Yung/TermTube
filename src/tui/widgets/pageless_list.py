"""Classic without pages: one continuous list that moves past the selected video."""

from __future__ import annotations

from collections.abc import Awaitable
from functools import partial

from textual.app import ComposeResult
from textual.binding import Binding
from textual.events import MouseScrollDown, MouseScrollUp
from textual.timer import Timer
from textual.widgets import ListView

from src.entries import Entry
from src.strings import text
from src.tui.pagination import Page
from src.tui.sliding import Frame, frame_for
from src.tui.widgets.page_indicator import PageIndicator
from src.tui.widgets.position_rail import PositionRail
from src.tui.widgets.video_list import VideoListPanel
from src.tui.widgets.video_rows import VideoListItem

_SHOWN_DWELL_S = 0.15
"""A held ``j`` changes the rows many times a second; who reads up on the rows shown hears of them once it rests."""


class _Rows(ListView):
    """The rows on screen. The keys a list view keeps for itself move through the whole list instead."""

    BINDINGS = [
        Binding("pagedown", "screen.page_next", show=False),
        Binding("pageup", "screen.page_prev", show=False),
        Binding("home", "screen.goto_start", show=False),
        Binding("end", "screen.goto_end", show=False),
    ]

    def action_cursor_down(self) -> None:
        self.parent.cursor_down()

    def action_cursor_up(self) -> None:
        self.parent.cursor_up()


class _PositionLine(PageIndicator):
    """``37 of 120`` where the page number stands; there is no page to click to."""

    ARROWS = False

    def _where(self) -> str:
        return text("page_indicator.position", current=self._current, total=self._total) if self._total else ""


class PagelessList(VideoListPanel):
    """The list with the selected video at a steady place (``Frame.slot``), sliding to the edges at both ends.

    ``_first`` is the first entry on screen and ``_place`` the row of the selected one, so ``_first + _place`` is its
    position. The row widgets stay where they are and are handed other entries. A "page" of the base is one screenful
    counted from the start: it numbers the entries for fetching ahead and for the memory bound, and nobody sees it.
    """

    LIST_VIEW = _Rows
    INDICATOR = _PositionLine

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._pool: list[VideoListItem] = []
        self._drawn = frame_for(1)
        self._shown_timer: Timer | None = None
        self._rail = PositionRail(top=1)

    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield self._rail

    def _init_pages(self) -> None:
        super()._init_pages()
        self._first = self._place = 0

    @property
    def _frame(self) -> Frame:
        return frame_for(self._height or self._list_height())

    @property
    def page_size(self) -> int:
        return frame_for(self._list_height()).size

    def _cut(self, entries: list[Entry], *, grouped: bool) -> list[Page]:
        frame = self._frame
        heights = tuple(frame.height(place, frame.slot) for place in range(frame.size))
        return [
            Page(start, heights[: len(entries) - start], (None,) * min(frame.size, len(entries) - start))
            for start in range(0, len(entries), frame.size)
        ]

    @property
    def entries_left(self) -> int:
        return len(self._view_entries()) - self._first if self._rows else 0

    @property
    def shown_entries(self) -> list[Entry]:
        return self._view_entries()[self._first:self._first + len(self._rows)]

    def _place_for(self, at: int) -> int:
        """Nearby the list moves by a row or two only; from further away the entry comes up at the steady place."""
        near = self._rows and abs(at - self._first - self._place) < self._frame.size
        return self._frame.toward_slot(self._place) if near else self._frame.slot

    def _draw(self, page_num: int, wanted: Entry, *, quiet: bool = False) -> None:
        self._show_rows()
        at = self._index_of(wanted)
        self._put(at, self._place_for(at), quiet=quiet)

    def _keep_place(self) -> None:
        """Rows were added or dropped, or the height changed: the selected video stays where it is on screen."""
        selected = self.selected_entry
        if not self._lv.display or not self._rows or not self._view_entries() or selected is None:
            self._update_page_indicator()
            return
        at = self._index_of(selected)
        if at is None:
            self.load_page(min(self._current_page, self.total_pages), focus=False)
            return
        frame = self._frame
        steady = self._place == self._drawn.slot
        self._put(at, frame.slot if steady else min(self._place, frame.size - 1), quiet=True)

    def _put(self, at: int, place: int, *, quiet: bool = False) -> None:
        """Show the entries around ``at``. ``quiet``: it was selected already, so say nothing."""
        entries, frame = self._view_entries(), self._frame
        self._drawn = frame
        self._first = first = frame.first(at, place, len(entries))
        self._place = place = at - first
        shown = entries[first:first + frame.size]
        self._grow_pool(shown)
        self._rows = self._pool[: len(shown)]
        for number, (row, entry) in enumerate(zip(self._rows, shown, strict=True)):
            vid = entry.get("id", "")
            row.show(entry, height=frame.height(number, place), label=self._day_label(first + number, number == 0),
                     quiet=number != place, marked=vid in self._marked, playing=bool(vid) and vid == self._playing_id)
        for number, row in enumerate(self._pool):
            row.display = number < len(shown)
        self._items_by_id = {row.entry["id"]: row for row in self._rows if row.entry.get("id")}
        with self._lv.prevent(ListView.Highlighted):
            self._lv.index = place
        if not quiet:
            self._lv.post_message(ListView.Highlighted(self._lv, self._rows[place]))
        self._current_page = self._page_at(at) or 1
        if not self._filter:
            self._visited = max(self._visited, first + len(shown))
        self._update_page_indicator()
        self._tell_shown()

    def _day_label(self, index: int, top: bool) -> str:
        """The day of an entry when it is the first of its day, and always on the top row."""
        if self._group_by is None or self._filter:
            return ""
        label = self._group_by(self._entries[index])
        return label if top or label != self._group_by(self._entries[index - 1]) else ""

    def _grow_pool(self, shown: list[Entry]) -> None:
        fresh = [VideoListItem(entry) for entry in shown[len(self._pool):]]
        if fresh and self._lv.is_attached:  # not while quitting: mounting would raise
            self._pool += fresh
            self.call_next(partial(self._finish_mount, self._lv.extend(fresh)))

    async def _finish_mount(self, mounted: Awaitable[None]) -> None:
        """Nothing is painted until new rows have their text."""
        with self.app.batch_update():
            await mounted

    def _render_rows(self, page: Page | None) -> list[Awaitable[None]]:
        """Only ever asked to empty the list here; the rows are kept for the next entries."""
        self._rows = []
        self._items_by_id.clear()
        for row in self._pool:
            row.display = False
        self._lv.index = None
        return []

    def _status_parts(self) -> list[str]:
        """The position names the total already."""
        return super()._status_parts() if self._filter else []

    def note_extended(self) -> None:
        self.set_progress("")

    def _tell_shown(self) -> None:
        if self._shown_timer is not None:
            self._shown_timer.stop()
        self._shown_timer = self.set_timer(_SHOWN_DWELL_S, self._post_shown)

    def _post_shown(self) -> None:
        self.post_message(self.PageShown())

    def _go(self, at: int, place: int) -> None:
        """The user moved to entry ``at``: show it, and ask for more on a new screenful or the last entry."""
        last = len(self._view_entries()) - 1
        at = max(0, min(at, last))
        if not self._rows or at == self._first + self._place:
            return
        page = self._current_page
        self._put(at, place)
        if at == last or self._current_page > page:
            self.post_message(self.MoreWanted(at_end=at == last))

    def cursor_down(self) -> None:
        self._go(self._first + self._place + 1, self._frame.toward_slot(self._place))

    def cursor_up(self) -> None:
        self._go(self._first + self._place - 1, self._frame.toward_slot(self._place))

    def cursor_first(self) -> None:
        self._go(0, 0)

    def cursor_last(self) -> None:
        self._go(len(self._view_entries()) - 1, self._frame.slot)

    def can_go_next(self) -> bool:
        return not self._is_loading and self._first + self._place < len(self._view_entries()) - 1

    def can_go_prev(self) -> bool:
        return not self._is_loading and self._first > 0

    def turn_page(self, step: int) -> bool:
        """One screenful: it starts right after the last entry on screen, or ends right before the first one."""
        if not (self.can_go_next() if step > 0 else self.can_go_prev()):
            return False
        slot, size = self._frame.slot, self._frame.size
        self._go(self._first + step * size + slot, slot)
        return True

    def _point_at(self, entry: Entry) -> None:
        """A clicked row is selected where it is, so that a second click hits it again."""
        at = self._index_of(entry)
        if at is not None:
            self._go(at, at - self._first)

    def append_pages(self, entries: list[Entry], show: bool) -> None:
        """The new entries go on below; the cursor stays where the user has it, also when they wait for them."""
        self.add_entries(entries)

    def show_next_page_loading(self) -> None:
        """The footer says that more is on its way (``set_progress``); the list stays."""

    def stop_waiting(self) -> None:
        """Nothing was put in the list's place."""

    def _footer_place(self) -> tuple[int, int, bool]:
        dropped = 0 if self._filter else self._dropped
        entries = self._view_entries() if self._rows else []
        self._rail.show(self._first, len(self._rows), len(entries), self._height)
        return dropped + self._first + self._place + 1, dropped + len(entries) if entries else 0, False

    def on_position_rail_jumped(self, event: PositionRail.Jumped) -> None:
        event.stop()
        self._go(round(event.part * (len(self._view_entries()) - 1)), self._frame.slot)

    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None:
        event.stop()
        self.cursor_down()

    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None:
        event.stop()
        self.cursor_up()
