"""A list without pages: a window over the entries that follows the cursor. What rows and cards share."""

from __future__ import annotations

from textual.timer import Timer

from src.entries import Entry
from src.strings import text
from src.tui.wheel import EVENTS_PER_ROW, WheelSteps
from src.tui.widgets.page_indicator import PageIndicator
from src.tui.widgets.video_list import VideoListPanel

_SHOWN_DWELL_S = 0.15
"""A held ``j`` changes the rows many times a second; who reads up on the rows shown hears of them once it rests."""


class PositionLine(PageIndicator):
    """``37 of 120`` where the page number stands; there is no page to click to."""

    ARROWS = False

    def _where(self) -> str:
        return text("page_indicator.position", current=self._current, total=self._total) if self._total else ""


class SlidingList(VideoListPanel):
    """``_first`` is the first entry on screen and ``_place`` counts from it to the selected one.

    A "page" of the base is one screenful counted from the start: it numbers the entries for fetching ahead and for
    the memory bound, and nobody sees it. A subclass gives ``_put``, ``_place_for``, ``_kept_place``, ``turn_page``,
    ``can_go_next`` and ``can_go_prev``.
    """

    INDICATOR = PositionLine

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._shown_timer: Timer | None = None
        self._steps = WheelSteps()

    def _init_pages(self) -> None:
        super()._init_pages()
        self._first = self._place = 0

    @property
    def entries_left(self) -> int:
        return len(self._view_entries()) - self._first if self._rows else 0

    @property
    def shown_entries(self) -> list[Entry]:
        return self._view_entries()[self._first:self._first + len(self._rows)]

    def _draw(self, page_num: int, wanted: Entry, *, quiet: bool = False) -> None:
        self._show_rows()
        at = self._index_of(wanted)
        self._put(at, self._place_for(at), quiet=quiet)

    def _keep_place(self) -> None:
        """Rows were added or dropped, or the size changed: the selected video stays where it is on screen."""
        selected = self.selected_entry
        if not self._lv.display or not self._rows or not self._view_entries() or selected is None:
            self._update_page_indicator()
            return
        at = self._index_of(selected)
        if at is None:
            self.load_page(min(self._current_page, self.total_pages), focus=False)
            return
        self._put(at, self._kept_place(at), quiet=True)

    def _window_shown(self, at: int, count: int) -> None:
        """``count`` entries from ``_first`` on are on screen with entry ``at`` selected."""
        self._current_page = self._page_at(at) or 1
        if not self._filter:
            self._visited = max(self._visited, self._first + count)
        self._update_page_indicator()
        self._tell_shown()

    def _day_label(self, index: int, top: bool) -> str:
        """The day of an entry when it is the first of its day, and always on the top row."""
        if self._group_by is None or self._filter:
            return ""
        label = self._group_by(self._entries[index])
        return label if top or label != self._group_by(self._entries[index - 1]) else ""

    def _is_end(self, at: int) -> bool:
        """Nothing held is further on than entry ``at``."""
        return at == len(self._view_entries()) - 1

    def _go(self, at: int, place: int) -> None:
        """The user moved to entry ``at``: show it, and ask for more on a new screenful or on reaching the end."""
        at = max(0, min(at, len(self._view_entries()) - 1))
        if not self._rows or at == self._first + self._place:
            return
        page, ended = self._current_page, self._is_end(self._first + self._place)
        self._put(at, place)
        at_end = self._is_end(at)
        if (at_end and not ended) or self._current_page > page:
            self.post_message(self.MoreWanted(at_end=at_end))

    def cursor_down(self) -> None:
        at = self._first + self._place + 1
        self._go(at, self._place_for(at))

    def cursor_up(self) -> None:
        at = self._first + self._place - 1
        self._go(at, self._place_for(at))

    def wheel(self, direction: int) -> None:
        """One event of the wheel or a trackpad; only every few of them move."""
        if self._steps.moves(direction, EVENTS_PER_ROW[self.app.config.scroll_speed]):
            self.roll(direction)

    def roll(self, direction: int) -> None:
        """One row on or back."""
        if direction > 0:
            self.cursor_down()
        else:
            self.cursor_up()

    def cursor_first(self) -> None:
        self._go(0, 0)

    def cursor_last(self) -> None:
        at = len(self._view_entries()) - 1
        self._go(at, self._place_for(at))

    def append_pages(self, entries: list[Entry], show: bool) -> None:
        """The new entries go on below; the cursor stays where the user has it, also when they wait for them."""
        self.add_entries(entries)

    def show_next_page_loading(self) -> None:
        """The footer says that more is on its way (``set_progress``); the list stays."""

    def stop_waiting(self) -> None:
        """Nothing was put in the list's place."""

    def _status_parts(self) -> list[str]:
        """The position names the total already."""
        return super()._status_parts() if self._filter else []

    def note_extended(self) -> None:
        self.set_progress("")

    def _footer_place(self) -> tuple[int, int, bool]:
        dropped = 0 if self._filter else self._dropped
        total = dropped + len(self._view_entries()) if self._rows else 0
        return dropped + self._first + self._place + 1, total, False

    def _tell_shown(self) -> None:
        if self._shown_timer is not None:
            self._shown_timer.stop()
        self._shown_timer = self.set_timer(_SHOWN_DWELL_S, self._post_shown)

    def _post_shown(self) -> None:
        self.post_message(self.PageShown())
