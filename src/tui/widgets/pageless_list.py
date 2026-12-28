"""Classic without pages: one continuous list that moves past the selected video."""

from __future__ import annotations

from collections.abc import Awaitable
from functools import partial

from textual.app import ComposeResult
from textual.binding import Binding
from textual.events import MouseScrollDown, MouseScrollUp
from textual.widgets import ListView

from src.entries import Entry
from src.tui.pagination import Page
from src.tui.sliding import Frame, frame_for
from src.tui.widgets.position_rail import PositionRail
from src.tui.widgets.sliding_list import SlidingList
from src.tui.widgets.video_rows import VideoListItem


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


class PagelessList(SlidingList):
    """The list with the selected video at a steady place (``Frame.slot``), sliding to the edges at both ends.

    ``_place`` is the row of the selected one. The row widgets stay where they are and are handed other entries.
    """

    LIST_VIEW = _Rows

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._pool: list[VideoListItem] = []
        self._drawn = frame_for(1)
        self._rail = PositionRail(top=1)

    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield self._rail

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

    def _place_for(self, at: int) -> int:
        """Nearby the list moves by a row or two only; from further away the entry comes up at the steady place."""
        near = self._rows and abs(at - self._first - self._place) < self._frame.size
        return self._frame.toward_slot(self._place) if near else self._frame.slot

    def _kept_place(self, at: int) -> int:
        frame = self._frame
        return frame.slot if self._place == self._drawn.slot else min(self._place, frame.size - 1)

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
        self._window_shown(at, len(shown))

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

    def _footer_place(self) -> tuple[int, int, bool]:
        entries = self._view_entries() if self._rows else []
        self._rail.show(self._first, len(self._rows), len(entries), self._height)
        return super()._footer_place()

    def on_position_rail_jumped(self, event: PositionRail.Jumped) -> None:
        event.stop()
        self._go(round(event.part * (len(self._view_entries()) - 1)), self._frame.slot)

    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None:
        event.stop()
        self.cursor_down()

    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None:
        event.stop()
        self.cursor_up()
