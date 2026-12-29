"""The words of a card stay inside their cells, whatever the script, and end in an ellipsis when cut."""

import pytest
from rich.cells import cell_len

from src.innertube_comments import Comment
from src.tui import card_text

TITLES = [
    "A plain title that is too long for two lines of a narrow card, by far",
    "日本語のとても長いタイトルが続いて行くので二行には入りません",
    "🎉🎊 Party 🎉🎊 mix 🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧🎧",
    "Donaudampfschifffahrtsgesellschaftskapitänsmützenabzeichenfabrikantenverein",
]


@pytest.mark.parametrize("title", TITLES)
@pytest.mark.parametrize("width", [5, 20, 23])
def test_a_long_title_is_wrapped_and_cut_to_its_lines(title, width):
    lines = card_text.wrap(title, width, 2)
    assert len(lines) == 2 and all(cell_len(line) <= width for line in lines)
    assert lines[-1].endswith("…")


def test_a_title_that_fits_is_left_alone():
    assert card_text.wrap("Two short\nlines", 12, 2) == ["Two short", "lines"]
    assert card_text.wrap("", 12, 2) == [""]
    assert card_text.wrap("x", 0, 2) == card_text.wrap("x", 5, 0) == []


def test_a_description_keeps_its_line_breaks_and_loses_its_blank_lines():
    assert card_text.paragraphs("one\n\n\ntwo two\nthree\n", 5, 4) == ["one", "two", "two", "three"]
    assert card_text.paragraphs("one\ntwo\nthree", 5, 2) == ["one", "two"]


@pytest.mark.parametrize("width", [8, 22, 40])
@pytest.mark.parametrize("entry", [
    {"uploader": "A Channel With A Long Name", "upload_date": "20250101"},
    {"uploader": "チャンネルの名前がとても長い", "view_count": 5_000_000},
    {"_is_channel": True, "subscriber_count": 1_200_000, "video_count": 12},
    {"_size": 5_000_000}, {},
])
def test_the_last_line_of_a_card_fits_and_keeps_its_fact(entry, width):
    who, fact = card_text.meta(entry, width)
    assert cell_len(who + fact) <= width


def test_the_corner_of_a_picture_says_the_length_the_place_reached_or_the_count():
    assert card_text.corner({"duration": 65}) == "1:05"
    assert card_text.corner({"duration": 600, "resume_s": 65}) == "▶ 1:05 / 10:00"
    assert card_text.corner({"_is_playlist": True, "playlist_count": 7}) == "≡ 7 videos"
    assert card_text.corner({}) == ""


def test_the_facts_name_the_channel_first_and_escape_it():
    entry = {"uploader": "[red]x", "duration": 60, "plays": 3, "resume_s": 5}
    facts = card_text.joined([card_text.channel_link(entry, "#ffffff"), card_text.facts(entry)])
    assert facts.index("screen.channel") < facts.index("1:00") < facts.index("stopped at 0:05") < facts.index("×3")
    assert "\\[red]x" in facts


def test_a_description_drops_ornament_lines_and_keeps_every_script():
    assert card_text.about("◣◣◣\nTV アニメ\n──────\n絶望\x1b\nplain", 20, 5) == ["TV アニメ", "絶望", "plain"]


def test_a_long_comment_header_keeps_the_name():
    pinned = Comment("@tidepool_listener", "2 weeks ago (edited)", "1.2K", "words", True)
    header = card_text.comment_lines([pinned], 40, "#ffffff")[0]
    assert "@tidepool_listen" in header and "▲ 1.2K" in header and "pinned" not in header


def test_every_comment_is_shown_whole_with_its_text_as_it_is():
    comments = [Comment("@a", "1d ago", "5", "one two [bold]x\x07", True), Comment("@b", "2d ago", "", "three")]
    lines = card_text.comment_lines(comments, 40, "#ffffff")
    assert "@a" in lines[0] and "▲ 5" in lines[0] and "pinned" in lines[0]
    assert "one two \\[bold]x" in lines[1] and "\x07" not in lines[1]
    assert "@b" in lines[3] and "three" in lines[4]
    long = Comment("@c", "1d ago", "", "word " * 60)
    assert sum("word" in line for line in card_text.comment_lines([long], 40, "#ffffff")) > 3


def test_the_sign_waits_until_it_is_known_that_no_picture_comes():
    assert card_text.sign({}, none=False) == ""
    assert card_text.sign({"_is_channel": True, "channel": "zoe"}, none=True) == "Z"
    assert card_text.sign({"_is_folder": True, "_is_parent": True}, none=False)
