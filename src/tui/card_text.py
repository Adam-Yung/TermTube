"""The words on and under a card, and those of the information area: plain text and markup, no widgets."""

from __future__ import annotations

from collections.abc import Sequence

from rich.cells import cell_len, chop_cells

from src.entries import Entry
from src.innertube_comments import Comment
from src.strings import text
from src.tui.fmt import (
    clip,
    escape_markup,
    fmt_age,
    fmt_clock,
    fmt_duration,
    fmt_size,
    fmt_subscribers,
    fmt_views,
)
from src.tui.widgets.row_markup import _fmt_watched

_SEP = " · "
_MUTED, _SOFT = "#9a9aa2", "#c4c4cc"
_NAME_ROOM = 16
"""Cells of an author's name kept before anything said about the comment."""
ALL_LINES = 10_000
"""More lines than any description or comment has: the box they are in scrolls."""


def wrap(value: str, width: int, lines: int) -> list[str]:
    """``value`` on at most ``lines`` lines of ``width`` cells, broken at spaces; what is left out ends in ``…``."""
    if width < 1 or lines < 1:
        return []
    out = [""]
    words = [part for word in value.split() for part in chop_cells(word, width)]
    for at, word in enumerate(words):
        longer = f"{out[-1]} {word}" if out[-1] else word
        if cell_len(longer) <= width:
            out[-1] = longer
        elif len(out) < lines:
            out.append(word)
        else:
            out[-1] = clip(" ".join([out[-1], *words[at:at + 3]]), width)
            break
    return out


def paragraphs(value: str, width: int, lines: int) -> list[str]:
    """A description on ``lines`` lines: its own line breaks kept, its blank lines left out."""
    out: list[str] = []
    for paragraph in filter(None, map(str.strip, value.splitlines())):
        if len(out) >= lines:
            break
        out += wrap(paragraph, width, lines - len(out))
    return out


def printable(value: str) -> str:
    """Text from a stranger without control characters; line breaks are kept."""
    return "".join(c for c in value.replace("\t", " ") if c == "\n" or c.isprintable())


def about(value: str, width: int, lines: int) -> list[str]:
    """A description as ``paragraphs``, without the lines that are only ornament (rules, arrows, boxes)."""
    words = (line for line in value.splitlines() if any(c.isalnum() for c in line))
    return paragraphs(printable("\n".join(words)), width, lines)


def _about_comment(item: Comment, room: int) -> str:
    """What follows the author. Where it does not fit, the pin goes first, then the age."""
    likes = text("cards.comment_likes", likes=item.likes) if item.likes else ""
    pinned = text("cards.comment_pinned") if item.pinned else ""
    for parts in ((item.age, likes, pinned), (item.age, likes), (likes,)):
        rest = "".join(_SEP + part for part in parts if part)
        if cell_len(rest) <= room:
            return rest
    return ""


def comment_lines(items: Sequence[Comment], width: int, accent: str) -> list[str]:
    """Every comment whole, each under its author and followed by a gap."""
    out: list[str] = []
    for item in items:
        body = paragraphs(printable(item.text), width, ALL_LINES)
        if not body:
            continue
        author = printable(item.author)
        rest = _about_comment(item, width - min(cell_len(author), _NAME_ROOM))
        who = clip(author, max(1, width - cell_len(rest)))
        out.append(f"[bold {accent}]{escape_markup(who)}[/][{_MUTED}]{escape_markup(rest)}[/]")
        out += [f"[{_SOFT}]{escape_markup(line)}[/]" for line in body]
        out.append("")
    return out


def is_folder(entry: Entry) -> bool:
    return bool(entry.get("_is_folder") or entry.get("_is_parent"))


def name(entry: Entry) -> str:
    if entry.get("_is_channel"):
        found = entry.get("channel") or entry.get("title") or entry.get("uploader")
        return " ".join((found or text("video_list.channel_fallback")).split())
    return " ".join((entry.get("title") or text("video_list.untitled")).split())


def owner(entry: Entry) -> str:
    return " ".join((entry.get("uploader") or entry.get("channel") or "").split())


def videos(entry: Entry) -> str:
    count = entry.get("playlist_count") if entry.get("_is_playlist") else entry.get("video_count")
    return text("video_list.videos", count=count) if count else ""


def subscribers(entry: Entry) -> str:
    count = fmt_subscribers(entry.get("subscriber_count"))
    return text("video_list.subscribers", count=count) if count else ""


def saved(entry: Entry) -> str:
    """Which forms of the video are on disk."""
    if entry.get("_missing_file"):
        return text("cards.file_missing")
    form = entry.get("_dl") or entry.get("_local_type")
    if form == "video" and entry.get("_has_audio"):
        form = "both"
    return text(f"cards.saved_{form}") if form in ("video", "audio", "both") else ""


def corner(entry: Entry) -> str:
    """The label in the lower right corner of a picture: the length and how far it was watched, or a count."""
    if entry.get("is_live"):
        return text("cards.live")
    if entry.get("_is_playlist"):
        return f"≡ {videos(entry)}" if videos(entry) else ""
    length = fmt_duration(entry.get("duration"))
    seen = entry.get("resume_s")
    return f"▶ {fmt_clock(seen)} / {length}" if seen and length else length


def meta(entry: Entry, width: int) -> tuple[str, str]:
    """The last line of a card: who it is by, cut to leave room for the one fact that follows."""
    if entry.get("_is_channel"):
        known = [part for part in (subscribers(entry), videos(entry)) if part]
        both = _SEP.join(known)
        return (both if cell_len(both) <= width else clip(known[0], width)), ""
    fact = (_fmt_watched(entry.get("watched_at")) or saved(entry) or fmt_age(entry.get("upload_date"))
            or entry.get("published_text") or fmt_views(entry.get("view_count")) or fmt_size(entry.get("_size")))
    who = owner(entry)
    if not who or not fact:
        return clip(who or fact, width), ""
    fact = _SEP + fact
    room = width - cell_len(fact)
    return (clip(who, room), fact) if room >= 6 else (clip(who, width), "")


def channel_link(entry: Entry, accent: str) -> str:
    """Who the video is by, a link to the channel page; nothing on a channel's own row."""
    who = "" if entry.get("_is_channel") else owner(entry)
    # screen.channel is resolved on the screen, not on this panel.
    return f"[bold {accent}][@click=screen.channel]{escape_markup(who)}[/][/]" if who else ""


def facts(entry: Entry) -> str:
    """What is known about the video, on one line."""
    size = [subscribers(entry), videos(entry), fmt_duration(entry.get("duration"))]
    reach = [fmt_views(entry.get("view_count")), fmt_age(entry.get("upload_date")) or entry.get("published_text")]
    out = [*_plain(size), *_state(entry), *_plain(reach)]
    return joined(out)


def joined(parts: Sequence[str]) -> str:
    return f"[{_MUTED}]{_SEP}[/]".join(part for part in parts if part)


def _plain(parts: list[str | None]) -> list[str]:
    return [f"[{_SOFT}]{escape_markup(part)}[/]" for part in parts if part]


def _state(entry: Entry) -> list[str]:
    """What this machine knows about the video: watched, stopped at, played how often."""
    seen, plays = entry.get("resume_s"), entry.get("plays") or 0
    parts = [
        (text("cards.stopped_at", clock=fmt_clock(seen)) if seen else "", "#6bff6b"),
        (_fmt_watched(entry.get("watched_at")), "#6699cc"),
        (f"×{plays}" if plays > 1 else "", _MUTED),
    ]
    return [f"[{color}]{escape_markup(part)}[/]" for part, color in parts if part]


def sign(entry: Entry, *, none: bool) -> str:
    """What stands in the place of a picture: nothing while it may still come."""
    if entry.get("_is_parent"):
        return text("cards.sign_parent")
    if entry.get("_is_folder"):
        return text("cards.sign_folder")
    if not none:
        return ""
    if entry.get("_is_channel"):
        return name(entry)[:1].upper()
    return text("cards.sign_audio" if entry.get("_local_type") == "audio" else "cards.sign_none")
