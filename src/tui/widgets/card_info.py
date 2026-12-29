"""The information area of the Modern look: the selected video in words, and the keys or the audio player beside it."""

from __future__ import annotations

from rich.cells import cell_len
from textual.app import ComposeResult
from textual.content import Content
from textual.message import Message
from textual.widgets import Static

from src import playlist
from src.entries import Entry
from src.innertube_comments import Comments
from src.local_files import is_local_id
from src.strings import text
from src.tui import card_text, keymap
from src.tui.fmt import clip, escape_markup
from src.tui.widgets.action_bar import ActionBar, accent_color
from src.tui.widgets.detail_panel import DetailPanel
from src.tui.widgets.info_box import InfoBox

_ALL = 10_000
"""More lines than any description has: the box scrolls."""
_TWO_LINE_TITLE_FROM = 6
"""Rows the area must have for a title of two lines; below that the description would lose its last ones."""
_FULL_PLAYER_ROWS = 4
_ROOM_FOR_COMMENTS = 33
"""Rows the framed column needs before the comments get a frame: under it the description keeps the space."""
_GROUPS = ("play", "save", "go", "list")
_GROUP_WIDTH = 6
_GAP = 2


class CardBar(ActionBar):
    """The keys, the audio player and the remove question in whatever rows the stylesheet gives, down to one."""

    _MOST_COLUMNS = 8

    def _most_rows(self) -> int:
        return self.size.height or 1

    def _seek_break(self) -> str:
        return "\n" if self.screen.has_class("-inspector") else "  "

    def render_actions(self) -> None:
        """Beside the cards the keys are listed by purpose; under them they stay the base's grid."""
        self._update_np_keys()
        if not self.screen.has_class("-inspector"):
            super().render_actions()
            return
        width = max(1, self.content_size.width - _GROUP_WIDTH)
        lines = _key_grid(self._action_entries(), width, accent_color(self))
        room = self.content_size.height or len(lines)
        if len(lines) > room:
            lines = [*lines[: room - 1], "…"]
        self.query_one("#ab-actions", Static).update("\n".join(lines))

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


def _key_grid(entries: list[tuple[str, str]], width: int, accent: str) -> list[str]:
    """The keys by purpose, each group's name beside its first line, all of them in one set of columns."""
    if not entries:
        return []
    groups = [[e for e in entries if keymap.group_of(e[0]) == group] for group in _GROUPS]
    keys = max(cell_len(key) for key, _ in entries)
    for cols in range(len(entries), 0, -1):
        rows = [(group, found[start:start + cols], start == 0)
                for group, found in zip(_GROUPS, groups, strict=True) for start in range(0, len(found), cols)]
        widths = [max((cell_len(row[at][1]) for _, row, _ in rows if at < len(row)), default=0) for at in range(cols)]
        if sum(widths) + cols * (keys + 1) + _GAP * (cols - 1) <= width:
            break
    lines = []
    for group, row, first in rows:
        cells = [
            f"[bold {accent}]{escape_markup(key)}[/]{' ' * (keys - cell_len(key))} "
            f"[dim]{escape_markup(label)}[/]{' ' * (widths[at] - cell_len(label))}"
            for at, (key, label) in enumerate(row)
        ]
        margin = (text(f"cards.group_{group}") if first else "").ljust(_GROUP_WIDTH)
        lines.append(f"[#777780]{margin}[/]{(' ' * _GAP).join(cells)}".rstrip())
    return lines


class CardInfo(DetailPanel):
    """The selected video in words. Under the cards it is one text; beside them it is framed, with the comments.

    Frames take their height from the window, never from the text: late text moves nothing, and long text scrolls.
    The picture is on the card, so none is shown or loaded here.
    """

    HAS_PICTURE = False

    class CommentsWanted(Message):
        """The comments frame shows a video whose comments are not known yet."""

        def __init__(self, video_id: str) -> None:
            super().__init__()
            self.video_id = video_id

    class MoreCommentsWanted(Message):
        """The reader is near the end of the comments and there is a next page."""

        def __init__(self, video_id: str) -> None:
            super().__init__()
            self.video_id = video_id

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._more_failed = False
        self._listed = ""
        self._answered = False
        self._asked = ""
        self._failed: Comments | None = None

    def compose(self) -> ComposeResult:
        yield InfoBox(id="card-info")
        yield InfoBox(id="card-about")
        yield InfoBox(id="card-comments")
        yield CardBar(id="action-bar")

    def on_mount(self) -> None:
        for wid, name in (("#card-info", "video"), ("#card-about", "about"), ("#card-comments", "comments")):
            self.query_one(wid).border_title = text(f"cards.frame_{name}")
        self.query_one("#card-info", InfoBox).show(text("cards.idle_hint"))

    def clear(self) -> None:
        self._current_id, self._last_entry, self._listed = "", None, ""
        for box, words in zip(self.query(InfoBox), (text("cards.idle_hint"), "", ""), strict=True):
            box.show(words)

    def update_basic(self, entry: Entry) -> None:
        self._current_id, self._last_entry, self._listed = entry.get("id", ""), entry, ""
        self._answered, self._asked, self._failed = False, "", None
        self._more_failed = False
        for box in self.query(InfoBox):
            box.scroll_home(animate=False, immediate=True)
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

    def refresh_comments(self, vid: str, comments: Comments) -> None:
        # A change of look or a closed page removes this panel while a request is out.
        if vid == self._current_id and self.is_attached:
            self._failed = comments if comments.state == "error" else None
            self.paint()

    def more_comments_failed(self, vid: str) -> None:
        """Said under the list, and not asked again until the cursor comes back to the video."""
        if vid == self._current_id and self.is_attached:
            self._more_failed = True
            self.paint()

    def on_info_box_near_end(self, message: InfoBox.NearEnd) -> None:
        vid = self._current_id
        known = self.app.comments.get(vid)
        if message.box.id == "card-comments" and known and known.more and not self._more_failed:
            self.post_message(self.MoreCommentsWanted(vid))

    def set_channel_mode(self) -> None:
        self.action_bar.display = False

    def set_video_mode(self) -> None:
        self.action_bar.display = True

    def fit(self) -> None:
        """The stylesheet does it."""

    def _ask_rerender(self) -> None:
        self.paint()

    def on_resize(self) -> None:
        self.paint()
        self.action_bar.render_actions()

    def boxes(self) -> list[InfoBox]:
        """Those with more to read, in the order ``Tab`` visits them."""
        found = [self.query_one(wid, InfoBox) for wid in ("#card-comments", "#card-about", "#card-info")]
        return [box for box in found if box.has_more]

    def paint(self) -> None:
        entry = self._last_entry
        if not entry:
            return
        side = self.screen.has_class("-inspector")
        self.set_class(not (self._has_comments(entry) and self.size.height >= _ROOM_FOR_COMMENTS), "-no-comments")
        self._fill("#card-info", lambda w, r: self._video_lines(entry, w) if side else self._lines(entry, w, r))
        if side:
            self._fill("#card-about", lambda w, _: self._about_lines(entry, w))
            self._fill("#card-comments", lambda w, _: self._comment_lines(entry, w))
        self.call_after_refresh(self._give_back_focus)

    def _fill(self, selector: str, lines) -> None:
        box = self.query_one(selector, InfoBox)
        width, rows = box.text_width, box.content_size.height
        if box.display and width and rows:
            box.show("\n".join(lines(width, rows)))

    def _give_back_focus(self) -> None:
        """A box that has nothing more to show, or is gone, does not keep the keys."""
        if not self.is_attached:
            return
        for box in self.query(InfoBox):
            box.can_focus = box.has_more  # a click on one that cannot move must not take the keys
        if not self.screen.is_active:
            return
        focused = self.app.focused
        if focused is None or (focused.parent is self and isinstance(focused, InfoBox) and not focused.has_more):
            self.screen.focus_videos()

    def _title(self, entry: Entry, width: int, lines: int) -> list[str]:
        title = card_text.wrap(card_text.name(entry), width, lines)
        return [f"[bold white]{escape_markup(line)}[/]" for line in title]

    def _video_lines(self, entry: Entry, width: int) -> list[str]:
        lines = self._title(entry, width, 3)
        lines += [card_text.channel_link(entry, accent_color(self)), card_text.facts(entry)]
        lines += [self._file_line(entry), self._playlist_line(width)]
        return [line for line in lines if line]

    def _about_lines(self, entry: Entry, width: int) -> list[str]:
        about = card_text.about(entry.get("description") or "", width, _ALL)
        if not about and self._waits_for_description(entry):
            return [text("detail_panel.loading")]
        return [f"[#a0a0a8]{escape_markup(line)}[/]" for line in about]

    def _comment_lines(self, entry: Entry, width: int) -> list[str]:
        vid = entry.get("id", "")
        known = self._failed or self.app.comments.get(vid)
        if known is None:
            if vid != self._asked:
                self._asked = vid
                self.post_message(self.CommentsWanted(vid))
            return [f"[dim]{text('cards.comments_loading')}[/]"]
        if known.state != "ok" or not known.items:
            state = "none" if known.state == "ok" else known.state
            return [f"[dim]{text(f'cards.comments_{state}')}[/]"]
        lines = card_text.comment_lines(known.items, width, accent_color(self))
        state = "failed" if self._more_failed else "loading" if vid in self.app.comments.loading else ""
        return [*lines, f"[dim]{text(f'cards.comments_more_{state}')}[/]"] if state else lines

    def _has_comments(self, entry: Entry) -> bool:
        vid = entry.get("id", "")
        special = any(entry.get(k) for k in ("_is_playlist", "_is_channel", "_is_folder", "_is_parent", "is_live"))
        return bool(vid) and not special and not vid.startswith("__") and not is_local_id(vid)

    def _lines(self, entry: Entry, width: int, rows: int) -> list[str]:
        lines = self._title(entry, width, 2 if rows >= _TWO_LINE_TITLE_FROM else 1)
        lines.append(card_text.joined([card_text.channel_link(entry, accent_color(self)), card_text.facts(entry)]))
        lines += [line for line in (self._file_line(entry), self._playlist_line(width)) if line]
        about = card_text.about(entry.get("description") or "", width, _ALL)
        if not about and self._waits_for_description(entry):
            return [*lines, text("detail_panel.loading")]
        return [*lines, *(f"[#8a8a92]{escape_markup(line)}[/]" for line in about)]

    def _playlist_line(self, width: int) -> str:
        if not self._listed:
            return ""
        return f"[#6699cc]{escape_markup(clip(text('cards.in_playlists', names=self._listed), width))}[/]"

    def _waits_for_description(self, entry: Entry) -> bool:
        vid = entry.get("id", "")
        return bool(vid) and not self._answered and not vid.startswith("__") and not entry.get("_is_playlist")
