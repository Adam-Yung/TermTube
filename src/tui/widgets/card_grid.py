"""One screenful of cards: the grid that places the pictures and draws the text under them and the cursor."""

from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple

from rich.segment import Segment
from rich.style import Style
from textual.events import Click, MouseScrollDown, MouseScrollUp
from textual.geometry import Region
from textual.message import Message
from textual.strip import Strip
from textual.widget import Widget

from src.entries import Entry
from src.strings import text
from src.tui import card_text, keymap
from src.tui.card_fit import CAPTION, CardFit, fit_cards
from src.tui.fmt import clip
from src.tui.widgets.action_bar import accent_color
from src.tui.widgets.card_picture import CardPicture, Labels

BACK = "#0f0f0f"


class Card:
    """What one card shows. The list panel changes it like a row of the classic list."""

    def __init__(
        self, grid: CardGrid, index: int, entry: Entry, *, marked: bool, playing: bool, day: str | None
    ) -> None:
        self._grid = grid
        self._index = index
        self.entry = entry
        self.marked = marked
        self.playing = playing
        self.day = day

    @property
    def shows(self) -> tuple[int, bool, bool, str | None]:
        """Equal for two cards that are drawn alike."""
        return id(self.entry), self.marked, self.playing, self.day

    def set_marked(self, marked: bool) -> None:
        self.marked = marked
        self.refresh_markup()

    def refresh_markup(self) -> None:
        self._grid.redraw(self._index)

    @property
    def labels(self) -> Labels:
        top = ["●" if self.marked else "", text("cards.playing") if self.playing else "", self.day or ""]
        return Labels(" ".join(part for part in top if part), card_text.corner(self.entry))


class _Look(NamedTuple):
    """The colours of a card's text."""

    title: Style
    who: Style
    fact: Style
    back: Style


@lru_cache(maxsize=16)
def _look(accent: str, selected: bool) -> _Look:
    back = _tint(accent, 0.30) if selected else BACK
    shades = ("#ffffff", accent, "#d0d0d8") if selected else ("#d6d6da", "#9a9aa2", "#73737c")
    title, who, fact = (Style(color=shade, bgcolor=back, bold=n == 0) for n, shade in enumerate(shades))
    return _Look(title, who, fact, Style(bgcolor=back))


def _tint(accent: str, amount: float) -> str:
    mixed = (round(int(accent[at:at + 2], 16) * amount + 14 * (1 - amount)) for at in (1, 3, 5))
    return "#" + "".join(f"{part:02x}" for part in mixed)


def _padded(parts: list[tuple[str, Style]], width: int, back: Style) -> Strip:
    return Strip([Segment(value, style) for value, style in parts if value]).adjust_cell_length(width, back)


class CardGrid(Widget, can_focus=True):
    """Draws the cards it is given in the grid that fits its size; ``index`` is the selected one.

    Only the words, the cursor and the gaps are its own cells. Each picture is a child, so a cursor move sends the
    terminal two captions and four edges, and an image already on screen is left alone.
    """

    ALLOW_SELECT = False
    BINDINGS = keymap.CARDS
    DEFAULT_CSS = "CardGrid { height: 1fr; }"

    class Clicked(Message):
        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    class Wheel(Message):
        def __init__(self, direction: int) -> None:
            super().__init__()
            self.direction = direction

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.fit: CardFit = fit_cards(1, 1)
        self.cards: list[Card] = []
        self.index = 0
        self._pictures: list[CardPicture] = []
        self._placed: tuple[CardFit, int] | None = None

    @property
    def selected_entry(self) -> Entry | None:
        return self.cards[self.index].entry if self.index < len(self.cards) else None

    def show(self, cards: list[Card], fit: CardFit, index: int) -> None:
        self.cards, self.fit, self.index = cards, fit, index
        self._place_pictures()
        for picture, card in zip(self._pictures, cards, strict=False):
            picture.set_card(card.entry, card.labels)
        self.refresh()

    def _place_pictures(self) -> None:
        """One picture widget per card, where the grid has it. They are kept and hidden, not removed."""
        if self._placed == (self.fit, len(self.cards)):
            return
        self._placed = self.fit, len(self.cards)
        fresh = [CardPicture() for _ in range(len(self.cards) - len(self._pictures))]
        self._pictures += fresh
        for index, picture in enumerate(self._pictures):
            picture.display = index < len(self.cards)
            if picture.display:
                x, y, _, _ = self.fit.cell(index)
                picture.styles.width, picture.styles.height = self.fit.picture(index)
                picture.styles.offset = (x + 1, y)
        if fresh:
            self.mount_all(fresh)

    def picture(self, index: int) -> CardPicture:
        return self._pictures[index]

    def select(self, index: int) -> None:
        if index != self.index and index < len(self.cards):
            old, self.index = self.index, index
            self._repaint(old)
            self._repaint(index)

    def redraw(self, index: int) -> None:
        """The card shows something else now."""
        if index < len(self.cards):
            card = self.cards[index]
            self._pictures[index].set_card(card.entry, card.labels)
            self._repaint(index)

    def refresh_theme(self) -> None:
        """The accent colour is read while drawing: draw everything again."""
        self.refresh()
        for picture in self._pictures:
            picture.refresh()

    def _repaint(self, index: int) -> None:
        """The edges and the text of a card; its picture is not in these regions."""
        x, y, width, height = self.fit.cell(index)
        rows = self.fit.picture(index)[1]
        if self.fit.tiles:
            self.refresh(Region(x, y, width, height))
        else:
            self.refresh(Region(x, y, 1, rows), Region(x + width - 1, y, 1, rows),
                         Region(x, y + rows, width, height - rows))

    def render_line(self, y: int) -> Strip:
        fit = self.fit
        blank = Style(bgcolor=BACK)
        row = next((r for r in range(fit.rows) if y < fit.ys[r + 1]), fit.rows)
        first = row * fit.cols
        shown = range(first, min(first + fit.cols, len(self.cards)))
        if not shown:
            return Strip.blank(self.size.width, blank)
        accent = accent_color(self)
        line = [self._card_line(index, y - fit.ys[row], accent) for index in shown]
        return Strip.join(line).adjust_cell_length(self.size.width, blank)

    def _card_line(self, index: int, y: int, accent: str) -> Strip:
        """Line ``y`` of a card: edge, content, edge. The selected card has a bar down both edges."""
        _, _, width, _ = self.fit.cell(index)
        cols, rows = self.fit.picture(index)
        entry, selected = self.cards[index].entry, index == self.index
        look = _look(accent, selected)
        if self.fit.tiles:
            line = self._tile_line(entry, y, (cols, rows), width - 2, look) if y < rows else None
        elif y < rows:
            line = Strip.blank(width - 2, Style(bgcolor=BACK))
        else:
            line = self._caption_line(entry, y - rows, width - 2, look)
        if line is None:
            return Strip.blank(width, Style(bgcolor=BACK))
        edge = Style(color=accent, bgcolor=BACK)
        left, right = ("▐", "▌") if selected else (" ", " ")
        return Strip([Segment(left, edge), *line, Segment(right, edge)], line.cell_length + 2)

    def _caption_line(self, entry: Entry, line: int, width: int, look: _Look) -> Strip | None:
        """The title, then who it is by and one fact; None for the blank line between two rows of cards."""
        caption = self.fit.caption
        if line >= caption or width < 1:
            return None
        if line < caption - 1:
            title = card_text.wrap(card_text.name(entry), width, caption - 1)
            return _padded([(title[line] if line < len(title) else "", look.title)], width, look.back)
        who, fact = card_text.meta(entry, width)
        return _padded([(who, look.who), (fact, look.fact)], width, look.back)

    def _tile_line(self, entry: Entry, line: int, picture: tuple[int, int], width: int, look: _Look) -> Strip:
        """A channel or folder: the name and what is known about it, to the right of its picture."""
        cols, rows = picture
        room = max(1, width - cols - 3)
        lines = [(part, look.title) for part in card_text.wrap(card_text.name(entry), room, CAPTION - 1)]
        lines.append((clip(card_text.meta(entry, room)[0], room), look.fact))
        top = max(0, (rows - len(lines)) // 2)
        words, style = lines[line - top] if top <= line < top + len(lines) else ("", look.title)
        beside = _padded([("  " + words, style)], width - cols, look.back)
        return Strip.join([Strip.blank(cols, look.back), beside])

    async def action_step(self, dx: int, dy: int) -> None:
        """Left of the first card the screen decides: the side list, where there is one."""
        if not self.parent.step(dx, dy):
            await self.run_action("screen.page_prev")

    async def action_turn(self, direction: int) -> None:
        """The screen turns, and fetches more or goes to the side list at the ends."""
        await self.run_action("screen.page_next" if direction > 0 else "screen.page_prev")

    def action_cursor_down(self) -> None:
        """The next card in reading order: what marking a card moves on to."""
        self.parent.cursor_down()

    def action_cursor_up(self) -> None:
        self.parent.cursor_up()

    def on_click(self, event: Click) -> None:
        event.stop()
        place = event.screen_offset - self.region.offset
        index = self.fit.index_at(place.x, place.y)
        if index < len(self.cards):
            self.post_message(self.Clicked(index))

    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None:
        event.stop()
        self.post_message(self.Wheel(1))

    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None:
        event.stop()
        self.post_message(self.Wheel(-1))
