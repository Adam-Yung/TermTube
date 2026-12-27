"""The markup of a list row (video, playlist or channel), cut to its width: the title, then a line of metadata."""

from __future__ import annotations

import time
from functools import lru_cache
from typing import NamedTuple

from rich.cells import cell_len
from textual.content import Content

from src.entries import Entry
from src.strings import text
from src.tui.fmt import clip, escape_markup, fmt_age, fmt_clock, fmt_duration, fmt_subscribers, fmt_views
from src.tui.pagination import IDEAL_ROWS, TEXT_ROWS

_DL_BADGES = {
    "video": "badge_dl_video",
    "audio": "badge_dl_audio",
    "both": "badge_dl_both",
    "": "badge_dl_remote",
}
_SEPS = ("  [dim]·[/dim]  ", " [dim]·[/dim] ")
_ROOMY_WIDTH = 56
"""Between metadata fields: roomy, and the narrow one for lists narrower than ``_ROOMY_WIDTH`` and long lines."""
NO_LIMIT = 10_000
_MIN_FIELD = 8  # cells of a channel name worth showing beside another field
_TITLE_MAX = 200  # a longer title is cut even where nothing says how wide the row is
_LABEL_GAP = 2
_LONG_TITLE_ROWS = 5
"""An entry this high gives a long title a second line and still has a blank one above and below."""


class _Field(NamedTuple):
    """One metadata field. When the line is too long the highest ``rank`` goes first."""

    text: str
    style: str
    rank: int


def row_markup(
    entry: Entry, theme_color: str, *, playing: bool = False, marked: bool = False,
    width: int = NO_LIMIT, height: int = IDEAL_ROWS, label: str = "", quiet: bool = False,
) -> str:
    """The lines of a row, none wider than ``width`` cells: title (two lines in a tall entry), then metadata.

    A ``label`` ends the title line at the right edge. ``quiet`` dims the channel, for rows with no gap between them,
    where the titles alone must lead the eye.
    """
    if entry.get("_is_channel"):
        title, badge, fields = _channel_parts(entry, theme_color)
    else:
        title = entry.get("title") or text("video_list.untitled")
        key = _badge_key(entry, playing)
        badge = text(f"video_list.{key}") if key else ""
        fields = _meta_fields(entry, f"dim {theme_color}" if quiet else theme_color)
    mark = f"[bold {theme_color}]●[/bold {theme_color}] " if marked else ""
    room = width - (cell_len(label) + _LABEL_GAP if label else 0)
    lines = _title_lines(title, mark, badge, room, 2 if height >= _LONG_TITLE_ROWS else 1)
    if label:
        lines[0] += " " * (room + _LABEL_GAP - _cells(lines[0])) + f"[bold #888888]{escape_markup(label)}[/]"
    if height >= TEXT_ROWS and fields:
        lines.append(_meta_line(fields, width))
    return "\n".join(lines)


@lru_cache(maxsize=1024)
def _cells(markup: str) -> int:
    return Content.from_markup(markup).cell_length


def _title_lines(title: str, mark: str, badge: str, width: int, rows: int) -> list[str]:
    """The title with its mark in front and its badge behind; the title alone is shortened to make room."""
    title = clip(" ".join(title.split()), _TITLE_MAX)
    before, after = _cells(mark) if mark else 0, _cells(badge) if badge else 0
    if after > width // 2:  # hardly any title would be left
        badge, after = "", 0
    if rows > 1 and before + cell_len(title) + after > width and (first := _fitting_words(title, width - before)):
        rest = clip(title[len(first):].strip(), width - after)
        return [mark + _title_markup(first), _title_markup(rest) + badge]
    return [mark + _title_markup(clip(title, width - before - after)) + badge]


def _title_markup(title: str) -> str:
    return f"[bold white]{escape_markup(title)}[/bold white]"


def _fitting_words(title: str, width: int) -> str:
    """The words that fit ``width`` cells; empty when the first one alone does not."""
    first = ""
    for word in title.split(" "):
        longer = f"{first} {word}".lstrip()
        if cell_len(longer) > width:
            break
        first = longer
    return first


def _meta_line(fields: list[_Field], width: int) -> str:
    """The fields that fit: the separators narrow, then whole fields go, and only then is the first one cut."""
    line = _join(fields, _SEPS[0])
    if width >= _ROOMY_WIDTH and _cells(line) <= width:
        return line
    kept = list(fields)
    while (over := _cells(_join(kept, _SEPS[1])) - width) > 0 and len(kept) > 2:
        kept.remove(max(kept, key=lambda field: field.rank))
    room = cell_len(kept[0].text) - max(over, 0)
    if room < _MIN_FIELD:
        kept, room = kept[:1], width
    kept[0] = kept[0]._replace(text=clip(kept[0].text, room))
    return _join(kept, _SEPS[1])


def _join(fields: list[_Field], separator: str) -> str:
    return separator.join(f"[{f.style}]{escape_markup(f.text)}[/{f.style}]" for f in fields)


def _channel_parts(entry: Entry, theme_color: str) -> tuple[str, str, list[_Field]]:
    name = (entry.get("channel") or entry.get("title") or entry.get("uploader")
            or text("video_list.channel_fallback"))
    subs = fmt_subscribers(entry.get("subscriber_count"))
    count = entry.get("video_count")
    fields = [
        _Field(text("video_list.subscribers", count=subs) if subs else "", "dim", 0),
        _Field(text("video_list.videos", count=count) if count else "", "dim", 1),
    ]
    return name, f" [{theme_color}]📺[/{theme_color}]", [f for f in fields if f.text]


def _badge_key(entry: Entry, playing: bool) -> str:
    """The one badge a row shows, by priority; empty for none."""
    if playing:
        return "badge_playing"
    if entry.get("_missing_file"):
        return "badge_file_missing"
    if entry.get("_is_folder"):
        return "badge_folder"
    if entry.get("_is_playlist"):
        return "badge_playlist"
    if "_dl" in entry:
        return _DL_BADGES[entry["_dl"]]
    return _origin_badge_key(entry)


def _origin_badge_key(entry: Entry) -> str:
    local_type = entry.get("_local_type", "")
    if local_type == "video":
        return "badge_video_audio" if entry.get("_has_audio", False) else "badge_video"
    if local_type == "audio":
        return "badge_audio"
    return "badge_youtube" if entry.get("_yt") or entry.get("source") == "yt" else ""


def _meta_fields(entry: Entry, theme_color: str) -> list[_Field]:
    """The second line's fields in the order they are read, without the ones this row does not have."""
    count = entry.get("playlist_count") if entry.get("_is_playlist", False) else None
    duration = fmt_duration(entry.get("duration"))
    resume = entry.get("resume_s")
    plays = entry.get("plays") or 0
    fields = [
        _Field(entry.get("uploader") or entry.get("channel") or "", theme_color, 0),
        _Field(text("video_list.videos", count=count) if count else "", "dim", 2),
        _Field(duration, "dim", 3 if not resume else 7),
        _Field(fmt_views(entry.get("view_count")), "dim", 5),
        _Field(fmt_age(entry.get("upload_date")) or entry.get("published_text") or "", "dim", 4),
        _Field(_fmt_watched(entry.get("watched_at")), "#6699cc", 2),
        _Field(f"▶ {fmt_clock(resume)} / {duration}" if resume and duration else "", "#6bff6b", 1),
        _Field(f"×{plays}" if plays > 1 else "", "dim", 6),
    ]
    return [f for f in fields if f.text]


def _fmt_watched(ts: float | None) -> str:
    if not ts:
        return ""
    delta = time.time() - ts
    if delta < 60:
        return text("video_list.watched_now")
    if delta < 3600:
        return text("video_list.watched_minutes", count=int(delta / 60))
    if delta < 86400:
        return text("video_list.watched_hours", count=int(delta / 3600))
    if delta < 86400 * 30:
        return text("video_list.watched_days", count=int(delta / 86400))
    return text("video_list.watched_months", count=int(delta / (86400 * 30)))
