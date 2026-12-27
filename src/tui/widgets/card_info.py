"""The information area of the Modern look: the selected video in words, and the keys or the audio player beside it."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.content import Content
from textual.widgets import Static

from src import playlist
from src.entries import Entry
from src.strings import text
from src.tui import card_text
from src.tui.fmt import clip, escape_markup
from src.tui.widgets.action_bar import ActionBar, accent_color
from src.tui.widgets.detail_panel import DetailPanel

_TWO_LINE_TITLE_FROM = 6
"""Rows the area must have for a title of two lines; below that the description would lose its last ones."""
_FULL_PLAYER_ROWS = 4


class CardBar(ActionBar):
    """The keys, the audio player and the remove question in whatever rows the stylesheet gives, down to one."""

    _MOST_COLUMNS = 8

    def _most_rows(self) -> int:
        return self.size.height or 1

    def _set_height(self, rows: int) -> None:
        """The stylesheet sets it."""

    def refresh_theme(self) -> None:
        super().refresh_theme()
        self.parent.paint()

    def show_prompt(self, markup: str) -> None:
        self.add_class("-asking")
        super().show_prompt(markup)

    def clear_prompt(self) -> None:
        self.remove_class("-asking")
        super().clear_prompt()

    def _refresh_player(self) -> None:
        super()._refresh_player()
        clock = f"  {self._time_line()}" if self.size.height < _FULL_PLAYER_ROWS else ""
        room = self.content_size.width - 2 - Content.from_markup(clock).cell_length
        title = clip(self._title, max(8, room))
        left = room - Content(title).cell_length - len(" · ")
        channel = f" [dim]· {escape_markup(clip(self._channel, left))}[/]" if self._channel and left > 3 else ""
        self.query_one("#np-title-line", Static).update(f"[bold white]♪ {escape_markup(title)}[/]{channel}{clock}")


class InfoText(Static):
    """The words beside the keys. They are cut for its size, which also changes when the keys are hidden."""

    def on_resize(self) -> None:
        self.parent.paint()


class CardInfo(DetailPanel):
    """Title, facts and as much of the description as fits, each on lines of its own: what arrives late moves nothing.

    The picture is on the card, so none is shown or loaded here.
    """

    HAS_PICTURE = False

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._listed = ""
        self._answered = False

    def compose(self) -> ComposeResult:
        yield InfoText(text("cards.idle_hint"), id="card-info", markup=True)
        yield CardBar(id="action-bar")

    def clear(self) -> None:
        self._current_id, self._last_entry, self._listed = "", None, ""
        self._text("#card-info", text("cards.idle_hint"))

    def update_basic(self, entry: Entry) -> None:
        self._current_id, self._last_entry, self._listed = entry.get("id", ""), entry, ""
        self._answered = False
        self.paint()
        self.action_bar.render_actions()

    def update_channel_entry(self, entry: Entry) -> None:
        self.update_basic(entry)

    def refresh_metadata(self, entry: Entry) -> None:
        if entry.get("id") == self._current_id:
            self._last_entry, self._answered = entry, True
            self.paint()

    def refresh_playlists(self, vid: str) -> None:
        names = playlist.video_playlists(vid) if vid and not vid.startswith("__") else []
        self._listed = ", ".join(names)
        self.paint()

    def set_channel_mode(self) -> None:
        self.action_bar.display = False

    def set_video_mode(self) -> None:
        self.action_bar.display = True

    def fit(self) -> None:
        """The stylesheet does it."""

    def _ask_rerender(self) -> None:
        self.paint()

    def paint(self) -> None:
        area = self.query_one("#card-info", Static)
        width, rows = area.content_size
        entry = self._last_entry
        if entry and width and rows:
            area.update("\n".join(self._lines(entry, width, rows)))

    def _lines(self, entry: Entry, width: int, rows: int) -> list[str]:
        title = card_text.wrap(card_text.name(entry), width, 2 if rows >= _TWO_LINE_TITLE_FROM else 1)
        lines = [f"[bold white]{escape_markup(line)}[/]" for line in title]
        lines.append(card_text.facts(entry, accent_color(self)))
        lines += [line for line in (self._file_line(entry), self._playlist_line(width)) if line]
        room = rows - len(lines)
        about = card_text.paragraphs(entry.get("description") or "", width, room)
        if room > 0 and not about and self._waits_for_description(entry):
            return [*lines, text("detail_panel.loading")]
        return [*lines[:rows], *(f"[#8a8a92]{escape_markup(line)}[/]" for line in about)]

    def _playlist_line(self, width: int) -> str:
        if not self._listed:
            return ""
        return f"[#6699cc]{escape_markup(clip(text('cards.in_playlists', names=self._listed), width))}[/]"

    def _waits_for_description(self, entry: Entry) -> bool:
        vid = entry.get("id", "")
        return bool(vid) and not self._answered and not vid.startswith("__") and not entry.get("_is_playlist")
