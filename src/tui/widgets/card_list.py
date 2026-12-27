"""The list panel of the Modern look: the pages of ``VideoListPanel`` as grids of picture cards."""

from __future__ import annotations

from collections.abc import Awaitable

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import LoadingIndicator, Static

from src.entries import Entry
from src.strings import text
from src.tui import card_text
from src.tui.card_fit import CardFit, cut_pages, fit_cards
from src.tui.card_pictures import CardPictures, Job, Key
from src.tui.pagination import Page
from src.tui.widgets.card_grid import Card, CardGrid
from src.tui.widgets.list_filter import FilterBar
from src.tui.widgets.page_indicator import PageIndicator
from src.tui.widgets.video_list import VideoListPanel

_HEAD_ROWS = 1
"""The line above the cards: breadcrumb, filter and page number."""


class CardPageIndicator(PageIndicator):
    """The page number, as wide as its text, at the end of the line above the cards."""

    def update_state(self, *args, **kwargs) -> None:
        width = self.render().cell_len
        super().update_state(*args, **kwargs)
        if self.render().cell_len != width:
            self.refresh(layout=True)


class CardListPanel(VideoListPanel):
    """What is held, marked and filtered is the base's; this class shows a page as cards and moves in two directions.

    A page is a slice of the held entries as long as the grid that fits the panel, so a resize cuts the pages again
    and the selected video stays, as in the base.
    """

    _fit: CardFit = fit_cards(120, 27)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._landing: int | None = None
        self._pictures = CardPictures(self, self._show_picture)

    def compose(self) -> ComposeResult:
        with Horizontal(id="card-head"):
            yield Static("", id="list-breadcrumb", markup=True)
            yield FilterBar(placeholder=text("video_list.filter_placeholder"), id="list-filter")
            yield CardPageIndicator(id="list-page-indicator")
        yield LoadingIndicator(id="list-loading-anim")
        yield Static("", id="list-message", markup=True)
        yield CardGrid(id="list-view")

    def on_unmount(self) -> None:
        self._pictures.clear()

    def clear_and_set_loading(self) -> None:
        self._pictures.forget_failures()
        super().clear_and_set_loading()

    def _fit_now(self) -> CardFit:
        tiles = bool(self._entries) and all(e.get("_is_channel") or card_text.is_folder(e) for e in self._entries)
        width = self.size.width or self.app.size.width
        comfy_window = self.app.size.width if self.app.config.card_size == "comfortable" else 0
        return fit_cards(width, max(1, self._list_height()), tiles, comfy_window)

    def _list_height(self) -> int:
        """Rows for cards. Before the first layout: about what the bars and the information area leave."""
        return (self.size.height or round(self.app.size.height * 0.7)) - _HEAD_ROWS

    @property
    def page_size(self) -> int:
        return self._fit.capacity

    def _paginate(self) -> None:
        self._fit = self._fit_now()
        super()._paginate()

    def _cut(self, entries: list[Entry], *, grouped: bool) -> list[Page]:
        return cut_pages(entries, self._fit.capacity, self._group_by if grouped else None)

    def _reflow(self) -> None:
        if self._fit != self._fit_now():
            self._paginate()
            self._keep_place()

    def _fit_rows(self, page: Page) -> bool:
        """True when the page on screen is this one already: nothing is drawn again."""
        entries = self._view_entries()[page.start:page.stop]
        return (self._lv.fit == self._fit and page.headers == self._headers and len(entries) == len(self._rows)
                and all(card.entry is entry for card, entry in zip(self._rows, entries, strict=True)))

    def _render_rows(self, page: Page | None) -> list[Awaitable[None]]:
        entries = self._view_entries()[page.start:page.stop] if page else []
        self._headers = page.headers if page else ()
        self._rows = [
            Card(
                self._lv, index, entry, marked=entry.get("id") in self._marked, day=self._headers[index],
                playing=bool(entry.get("id")) and entry.get("id") == self._playing_id,
            )
            for index, entry in enumerate(entries)
        ]
        self._items_by_id = {card.entry["id"]: card for card in self._rows if card.entry.get("id")}
        return []

    def _put_rows(self, page: Page, wanted: Entry, quiet: bool) -> None:
        self._render_rows(page)
        index = next(i for i, card in enumerate(self._rows) if card.entry is wanted)
        self._lv.show(self._rows, self._fit, index)
        if not quiet:
            self.post_message(self.Selected(wanted))

    def _page_on_screen(self, page_num: int, page: Page) -> None:
        super()._page_on_screen(page_num, page)
        self._want_pictures()

    def _picture_key(self, index: int, entry: Entry) -> Key:
        return Key(entry.get("id", ""), *self._fit.picture(index))

    def _want_pictures(self) -> None:
        """Those of this page first, then those of the next one, which is where most people go."""
        ahead = self._view_pages().get(self._current_page + 1)
        entries = self._view_entries()[ahead.start:ahead.stop] if ahead else []
        self._pictures.want([
            Job(self._picture_key(index, entry), entry)
            for page in (self.shown_entries, entries) for index, entry in enumerate(page)
            if entry.get("id") and not card_text.is_folder(entry)
        ])
        for card in self._rows:
            self._show_picture(card.entry.get("id", ""))

    def _show_picture(self, vid: str) -> None:
        for index, card in enumerate(self._rows):
            if card.entry.get("id", "") == vid:
                key = self._picture_key(index, card.entry)
                self._lv.picture(index).set_art(self._pictures.get(key), none=self._pictures.has_none(key))

    def update_entry_by_id(self, vid_id: str, entry: Entry) -> None:
        card = self._items_by_id.get(vid_id)
        address = card.entry.get("thumbnail") if card else None
        super().update_entry_by_id(vid_id, entry)
        self._pictures.update_entry(entry)
        if entry.get("thumbnail") != address:
            self._pictures.try_again(vid_id)

    @property
    def selected_entry(self) -> Entry | None:
        return self._lv.selected_entry if self._rows else None

    def pick(self, index: int) -> None:
        """Put the cursor on a card of this page."""
        if self._rows and index != self._lv.index:
            self._lv.select(index)
            self.post_message(self.Selected(self._rows[index].entry))

    def cursor_first(self) -> None:
        self.pick(0)

    def cursor_last(self) -> None:
        self.pick(len(self._rows) - 1)

    def step(self, dx: int, dy: int) -> int:
        """Move by a card. At the edge of the page nothing moves: the return value is the direction to turn, or 0."""
        count, cols, rows = len(self._rows), self._fit.cols, self._fit.rows
        row, col = divmod(self._lv.index, cols) if count else (0, 0)
        to_row, to_col = row + dy, col + dx
        if count and 0 <= to_row and 0 <= to_col < cols and to_row * cols < count:
            to = to_row * cols + to_col
            if to < count or dy:  # below the last card of a short row: that card
                self.pick(min(to, count - 1))
                return 0
        if dy < 0 and not self.can_go_prev():  # only `h` goes on to the side list
            return 0
        self._land_on(dx + dy, to_row % rows if dy else row, to_col % cols if dx else col)
        return dx + dy

    def turn(self, direction: int) -> int:
        """Set up a whole page's turn, the cursor staying where it is on the screen; returns the direction."""
        self._land_on(direction, *divmod(self._lv.index, self._fit.cols))
        return direction

    def _land_on(self, direction: int, row: int, col: int) -> None:
        """Where the cursor comes in on the next page: that card, or on a short page the nearest one."""
        page = self._view_pages().get(self._current_page + direction)
        if not page:
            self._landing = None
            return
        last_row, last_col = divmod(page.stop - page.start - 1, self._fit.cols)
        if row >= last_row:
            row, col = last_row, min(col, last_col)
        self._landing = page.start + row * self._fit.cols + col

    def load_page(
        self, page_num: int, *, cursor: str = "first", focus_id: str | None = None, focus: bool = True
    ) -> bool:
        landing, self._landing = self._landing, None
        page = self._view_pages().get(page_num)
        if landing is not None and page and focus_id is None and page.start <= landing < page.stop:
            focus_id = self._view_entries()[landing].get("id")
        return super().load_page(page_num, cursor=cursor, focus_id=focus_id, focus=focus)

    def on_card_grid_clicked(self, event: CardGrid.Clicked) -> None:
        event.stop()
        if event.index == self._lv.index:
            self.post_message(self.Activated(self._rows[event.index].entry))
        else:
            self.pick(event.index)

    def on_card_grid_wheel(self, event: CardGrid.Wheel) -> None:
        event.stop()
        self.post_message(self.PageChangeRequested(self.turn(event.direction)))
