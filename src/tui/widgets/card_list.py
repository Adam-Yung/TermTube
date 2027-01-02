"""The list panel of the Modern look: a sliding list drawn as a grid of picture cards."""

from __future__ import annotations

from collections.abc import Awaitable

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import LoadingIndicator, Static

from src.entries import Entry
from src.strings import text
from src.tui import card_text
from src.tui.card_art import SIXEL, cell_pixels
from src.tui.card_fit import PER_ROW, CardFit, cut_pages, fit_cards
from src.tui.card_pictures import CardPictures, Job, Key
from src.tui.pagination import Page
from src.tui.sliding import first_row
from src.tui.widgets.card_grid import Card, CardGrid
from src.tui.widgets.list_filter import FilterBar
from src.tui.widgets.sliding_list import PositionLine, SlidingList

_HEAD_ROWS = 1
"""The line above the cards: breadcrumb, filter and position."""


class CardPositionLine(PositionLine):
    """The position, as wide as its text, at the end of the line above the cards."""

    def update_state(self, *args, **kwargs) -> None:
        width = self.render().cell_len
        super().update_state(*args, **kwargs)
        if self.render().cell_len != width:
            self.refresh(layout=True)


class CardListPanel(SlidingList):
    """The window is whole rows of cards and moves by rows; ``_place`` counts the cards before the selected one.

    What is held, marked and filtered is the base's. A resize keeps the selected video and its row on screen.
    """

    INDICATOR = CardPositionLine
    _fit: CardFit = fit_cards(120, 27)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._pictures = CardPictures(self, self._show_picture)

    def compose(self) -> ComposeResult:
        with Horizontal(id="card-head"):
            yield Static("", id="list-breadcrumb", markup=True)
            yield FilterBar(placeholder=text("video_list.filter_placeholder"), id="list-filter")
            yield self.INDICATOR(id="list-page-indicator")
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
        return fit_cards(width, max(1, self._list_height()), tiles, PER_ROW[self.app.config.card_size], cell_pixels())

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
        return cut_pages(entries, self._fit.capacity)

    def _reflow(self) -> None:
        if self._fit != self._fit_now():
            self._paginate()
            self._keep_place()

    def _row_count(self) -> int:
        return -(-len(self._view_entries()) // self._fit.cols)

    def _place_for(self, at: int) -> int:
        """The grid moves only when the row of ``at`` would be an outer one."""
        cols = self._fit.cols
        top = first_row(at // cols, self._first // cols, self._fit.rows, self._row_count())
        return at - top * cols

    def _kept_place(self, at: int) -> int:
        """The row on screen the selected card had, in the grid as it is now."""
        row = self._place // self._lv.fit.cols
        return min(row, self._fit.rows - 1) * self._fit.cols + at % self._fit.cols

    def _is_end(self, at: int) -> bool:
        return at // self._fit.cols == (len(self._view_entries()) - 1) // self._fit.cols

    def _put(self, at: int, place: int, *, quiet: bool = False) -> None:
        """Show the rows with entry ``at`` about ``place`` cards in. Cards that stay where they are stay drawn."""
        cols = self._fit.cols
        top = max(0, min(at // cols - place // cols, self._row_count() - self._fit.rows))
        self._first, self._place = top * cols, at - top * cols
        entries = self._view_entries()[self._first:self._first + self._fit.drawn]
        cards = [
            Card(
                self._lv, index, entry, marked=entry.get("id") in self._marked,
                day=self._day_label(self._first + index, index == 0),
                playing=bool(entry.get("id")) and entry.get("id") == self._playing_id,
            )
            for index, entry in enumerate(entries)
        ]
        if self._lv.fit == self._fit and [c.shows for c in cards] == [c.shows for c in self._rows]:
            self._lv.select(self._place)
        else:
            self._hold(cards)
            self._lv.show(cards, self._fit, self._place)
        self._window_shown(at, len(self.shown_entries))
        self._want_pictures()
        if not quiet:
            self.post_message(self.Selected(entries[self._place]))

    def _hold(self, cards: list[Card]) -> None:
        self._rows = cards
        self._items_by_id = {card.entry["id"]: card for card in cards if card.entry.get("id")}

    def _render_rows(self, page: Page | None) -> list[Awaitable[None]]:
        """Only ever asked to empty the grid; ``_put`` fills it."""
        self._pictures.want([])
        self._hold([])
        self._lv.show([], self._fit, 0)
        return []

    @property
    def shown_entries(self) -> list[Entry]:
        """The videos on whole cards: a cut-off one is not yet seen."""
        return super().shown_entries[:self._fit.capacity]

    def _picture_key(self, index: int, entry: Entry) -> Key:
        """A sixel cannot be clipped by the terminal, so a cut-off one is made for the rows that show."""
        cols, rows = self._fit.art
        left = self._list_height() - self._fit.cell(index)[1]
        cut = left if 0 < left < rows and self._pictures.protocol_now() == SIXEL else 0
        return Key(entry.get("id", ""), cols, rows, cut)

    def _want_pictures(self) -> None:
        """Those on screen first, then the screenful below, where most people go, then the row above."""
        start, size, cols = self._first, self._fit.capacity, self._fit.cols
        held = self._view_entries()
        near = [*range(start, min(start + 2 * size, len(held))), *range(max(0, start - cols), start)]
        self._pictures.want([
            Job(self._picture_key(self._screen_index(position), held[position]), held[position])
            for position in near
            if held[position].get("id") and not card_text.is_folder(held[position])
        ])
        for index, card in enumerate(self._rows):
            self._place_picture(index, card)

    def _screen_index(self, position: int) -> int:
        """The card an entry is on; one off screen counts as the whole card of its column in the first row."""
        on_screen = position - self._first
        return on_screen if 0 <= on_screen < len(self._rows) else position % self._fit.cols

    def _show_picture(self, vid: str) -> None:
        for index, card in enumerate(self._rows):
            if card.entry.get("id", "") == vid:
                self._place_picture(index, card)

    def _place_picture(self, index: int, card: Card) -> None:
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
        """Put the cursor on a card on screen; the grid stays, unless the card is cut off and has to come in."""
        if index < len(self._rows):
            at = self._first + index
            self._go(at, index if index < self._fit.capacity else self._place_for(at))

    def step(self, dx: int, dy: int) -> bool:
        """``dx`` cards on in reading order or ``dy`` rows down. False: left of the first card there is no more."""
        at, last = self._first + self._place, len(self._view_entries()) - 1
        if not self._rows:
            return dx >= 0
        to = at + dx + dy * self._fit.cols
        if to < 0:
            return dx >= 0
        if to > last and (not dy or self._is_end(at)):
            return True
        to = min(to, last)  # below the last card of a short row: that card
        self._go(to, self._place_for(to))
        return True

    def can_go_next(self) -> bool:
        return not self._is_loading and bool(self._rows) and not self._is_end(self._first + self._place)

    def can_go_prev(self) -> bool:
        return not self._is_loading and self._first + self._place >= self._fit.cols

    def turn_page(self, step: int) -> bool:
        """One screenful, the cursor keeping its place on screen, or as near as the ends of the list allow."""
        if not (self.can_go_next() if step > 0 else self.can_go_prev()):
            return False
        self._shift(step * self._fit.rows)
        return True

    def roll(self, direction: int) -> None:
        """The grid moves a row and the cursor keeps its place on screen."""
        if self.can_go_next() if direction > 0 else self.can_go_prev():
            self._shift(direction)

    def _shift(self, rows: int) -> None:
        at, last, cols = self._first + self._place, len(self._view_entries()) - 1, self._fit.cols
        to = at + rows * cols
        if to < 0:
            to = at % cols
        elif to > last:
            to = min(last, last // cols * cols + at % cols)
        top = max(0, min(self._first // cols + rows, self._row_count() - self._fit.rows))
        self._go(to, to - top * cols)

    def on_card_grid_clicked(self, event: CardGrid.Clicked) -> None:
        event.stop()
        if event.index == self._lv.index:
            self.post_message(self.Activated(self._rows[event.index].entry))
        else:
            self.pick(event.index)

    def on_card_grid_wheel(self, event: CardGrid.Wheel) -> None:
        event.stop()
        self.wheel(event.direction)
