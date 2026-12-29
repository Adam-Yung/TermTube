"""Pictures of the cards: half blocks, kitty placeholders and sixels, checked as the terminal would read them."""

import base64
import re
from io import BytesIO

import pytest
from PIL import Image
from rich.cells import cell_len

from src.tui import card_art

COLS, ROWS = 24, 7
TRANSMIT = re.compile(r"\x1b_Gi=(\d+),f=100,q=2,m=([01]);([A-Za-z0-9+/=]*)\x1b\\")
PLACE = re.compile(r"\x1b_Ga=p,U=1,i=(\d+),c=(\d+),r=(\d+),q=2\x1b\\")


@pytest.fixture(autouse=True)
def outside_tmux(monkeypatch):
    """The messages are read bare, also when the tests themselves run inside tmux."""
    monkeypatch.setattr("textual_image._tmux.IS_TMUX", False)


@pytest.fixture
def photo(tmp_path, monkeypatch):
    monkeypatch.setattr(card_art, "cell_pixels", lambda: (10, 20))
    path = tmp_path / "p.jpg"
    Image.effect_noise((320, 180), 60).convert("RGB").save(path)
    return path


def make(path, protocol="", whole=False, sent=None):
    write = sent.append if sent is not None else lambda _: None
    return card_art.make_art(path, COLS, ROWS, protocol=protocol, whole=whole, write=write)


@pytest.mark.parametrize("protocol", ["", card_art.KITTY, card_art.SIXEL])
def test_every_form_covers_exactly_its_cells(photo, protocol):
    lines = make(photo, protocol).lines
    assert len(lines) == ROWS
    assert all(line.cell_length == cell_len(line.text) == COLS for line in lines)


def test_half_blocks_take_two_pixels_of_a_column(tmp_path):
    path = tmp_path / "two.png"
    image = Image.new("RGB", (COLS, ROWS * 2), "#ff0000")
    image.paste("#0000ff", (0, 1, COLS, 2))
    image.save(path)
    first = make(path).lines[0]
    assert len(first) == 1, "neighbours of one colour are one segment"
    style = next(iter(first)).style
    assert style.color.triplet.hex == "#ff0000" and style.bgcolor.triplet.hex == "#0000ff"


def test_a_square_avatar_is_shown_whole(tmp_path):
    path = tmp_path / "avatar.png"
    Image.new("RGB", (88, 88), "#ffffff").save(path)
    line = make(path, whole=True).lines[ROWS // 2]
    edge, middle = line.crop(0, 1), line.crop(COLS // 2, COLS // 2 + 1)
    assert next(iter(edge)).style.color.triplet.hex == card_art.EMPTY
    assert next(iter(middle)).style.color.triplet.hex == "#ffffff"


def test_kitty_gets_the_image_in_one_write_and_cells_that_name_it(photo):
    sent = []
    art, other = make(photo, card_art.KITTY, sent=sent), make(photo, card_art.KITTY, sent=sent)
    assert len(sent) == 2 and art.kitty_id != other.kitty_id
    pieces = TRANSMIT.findall(sent[0])
    assert {int(image_id) for image_id, _, _ in pieces} == {art.kitty_id}
    assert [more for _, more, _ in pieces] == ["1"] * (len(pieces) - 1) + ["0"]
    assert all(len(piece) <= 4096 for _, _, piece in pieces)
    image = Image.open(BytesIO(base64.b64decode("".join(piece for _, _, piece in pieces))))
    assert image.width <= 320 and image.height <= 180, "never more pixels than the file has"
    assert PLACE.findall(sent[0]) == [(str(art.kitty_id), str(COLS), str(ROWS))]
    red, green, blue = next(iter(art.lines[0])).style.color.triplet
    assert red << 16 | green << 8 | blue == art.kitty_id


def test_inside_tmux_every_kitty_message_is_wrapped_to_pass_through(photo, monkeypatch):
    monkeypatch.setattr("textual_image._tmux.IS_TMUX", True)
    sent = []
    art = make(photo, card_art.KITTY, sent=sent)
    for message in (sent[0], card_art.kitty_delete(art.kitty_id)):
        bare = re.sub(r"\x1bPtmux;(?:\x1b\x1b|[^\x1b])*\x1b\\", "", message)
        assert message and not bare, "tmux drops what is outside its envelope"


def test_a_kitty_cell_keeps_its_place_when_a_label_cuts_the_line(photo):
    line = make(photo, card_art.KITTY).lines[3]
    assert line.crop(5, 6).text == "\U0010eeee" + card_art._MARKS[3] + card_art._MARKS[5]


def test_kitty_can_name_every_cell_of_the_widest_card():
    assert len(set(card_art._MARKS)) == 96


def test_a_sixel_is_one_sequence_of_the_size_of_its_cells(photo):
    sixel = make(photo, card_art.SIXEL).sixel
    assert sixel.startswith("\x1bP") and sixel.endswith("\x1b\\") and sixel.count("\x1b") == 2
    width, height = map(int, re.search(r'"1;1;(\d+);(\d+)', sixel).groups())
    assert (width, height) == (COLS * 10, ROWS * 20)


def test_a_file_that_is_no_image_is_an_error(tmp_path):
    path = tmp_path / "page.jpg"
    path.write_bytes(b"<html>")
    with pytest.raises(OSError):
        make(path)


def _edged(path, size):
    """A white 16:9 picture with a red frame, in black bars where ``size`` is taller."""
    width, height = size
    inner = round(width * 9 / 16)
    image = Image.new("RGB", size, "#000000")
    top = (height - inner) // 2
    image.paste("#ff0000", (0, top, width, top + inner))
    image.paste("#ffffff", (24, top + 24, width - 24, top + inner - 24))
    image.save(path)
    return path


@pytest.mark.parametrize("size", [(320, 180), (480, 360)], ids=["wide", "with bars"])
def test_all_four_edges_of_the_16_by_9_picture_show_and_no_bars(tmp_path, size):
    """6 rows of 28 half-block cells are well off 16:9: the picture is stretched into them, not cropped."""
    path = _edged(tmp_path / "edged.png", size)
    lines = card_art.make_art(path, 28, 6, protocol="", whole=False, write=print).lines
    top = [segment.style.color.triplet for segment in lines[0] for _ in segment.text]
    bottom = [segment.style.bgcolor.triplet for segment in lines[-1] for _ in segment.text]
    edges = [top[14], top[0], top[-1], bottom[14]]
    assert all(colour.red > 200 and colour.green < 80 for colour in edges), edges
