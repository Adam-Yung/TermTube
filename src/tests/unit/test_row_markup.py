"""The text of a list row never needs more cells or lines than its entry has."""

import pytest
from rich.cells import cell_len
from textual.content import Content

from src.tui.fmt import clip
from src.tui.widgets.row_markup import row_markup

ROW = {
    "id": "x", "title": "How the [very] long title of a 日本語 video is shortened to the width of its list",
    "uploader": "Terminal Tuesdays", "duration": 942, "view_count": 512_000, "published_text": "3 days ago",
    "watched_at": 1, "plays": 3, "resume_s": 70, "_yt": True,
}
CHANNEL = {"_is_channel": True, "channel": "A channel with quite a long name", "subscriber_count": 1_200_000,
           "video_count": 340}


def lines(entry, width, height=4, **state):
    return Content.from_markup(row_markup(entry, "#ff4444", width=width, height=height, **state)).plain.split("\n")


@pytest.mark.parametrize("entry", [ROW, CHANNEL, {"id": "x"}, {**ROW, "uploader": ""}])
@pytest.mark.parametrize("width", [1, 5, 12, 28, 31, 49, 80, 200])
@pytest.mark.parametrize("height", [1, 2, 3, 4, 5, 6])
def test_no_line_is_wider_and_no_row_has_more_lines_than_its_entry(entry, width, height):
    shown = lines(entry, width, height, marked=width > 5, playing=height % 2 == 0)
    assert len(shown) <= min(height, 3)
    assert all(cell_len(line) <= width for line in shown)


def test_the_badge_stays_when_the_title_is_cut():
    title, _meta = lines(ROW, 31)
    assert title.endswith("… YT") and title.startswith("How the [very]")


def test_whole_fields_go_before_anything_is_cut():
    row = {"title": "T", "uploader": "Orbit Lab", "duration": 1174, "view_count": 1_400_000, "published_text": "3d ago"}
    assert lines(row, 80)[1] == "Orbit Lab  ·  19:34  ·  1.4M views  ·  3d ago"
    assert lines(row, 49)[1] == "Orbit Lab · 19:34 · 1.4M views · 3d ago"
    assert lines(row, 31)[1] == "Orbit Lab · 19:34 · 3d ago"
    assert lines(row, 20)[1] == "Orbit Lab · 19:34"
    assert lines(row, 16)[1] == "Orbit L… · 19:34"
    assert lines(row, 9)[1] == "Orbit Lab"


def test_a_long_title_gets_a_second_line_only_in_a_tall_entry():
    assert len(lines(ROW, 40, height=4)) == 2
    first, second, _meta = lines(ROW, 40, height=5)
    assert not first.endswith("…") and second.endswith("YT")
    assert len(lines({**ROW, "title": "Short"}, 40, height=5)) == 2


def test_an_entry_of_one_row_shows_the_title():
    assert lines({"title": "T", "uploader": "U"}, 40, height=1) == ["T"]


@pytest.mark.parametrize("text,cells,want", [
    ("abc", 3, "abc"), ("abcd", 3, "ab…"), ("a bc", 3, "a…"), ("日本語", 4, "日…"),
    ("abc", 1, "…"), ("abc", 0, ""), ("abc", -2, ""),
])
def test_clip(text, cells, want):
    assert clip(text, cells) == want


@pytest.mark.parametrize("title", ["Short", "夜の散歩 🎵 " * 12])
@pytest.mark.parametrize("width", [20, 38, 80])
def test_a_label_ends_the_title_line_and_the_title_gives_way(title, width):
    first = lines({**ROW, "title": title}, width, 2, label="Yesterday")[0]
    assert first.endswith("  Yesterday") and cell_len(first) == width


def test_a_quiet_row_dims_the_channel_and_says_the_same():
    assert row_markup(ROW, "#ff4444", quiet=True) != row_markup(ROW, "#ff4444")
    assert lines(ROW, 60, 2, quiet=True) == lines(ROW, 60, 2)
