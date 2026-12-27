"""Pictures of the cards: the small file, its place beside the large one, and the order they are made in."""

from functools import partial

import pytest
from PIL import Image

from src import thumbnail_http
from src.tui.card_pictures import Job, Key, PictureQueue
from src.ui import thumbnail

VID = "abc123def45"


def job(vid: str, cols: int = 20) -> Job:
    return Job(Key(vid, cols, 5), {"id": vid})


def _serve(asked: list, url: str, path: str, *, insecure: bool) -> bool:
    asked.append(url)
    Image.new("RGB", (8, 8)).save(path, "JPEG")
    return True


@pytest.fixture
def asked(tmp_path, monkeypatch):
    monkeypatch.setattr(thumbnail, "THUMB_DIR", tmp_path)
    urls = []
    monkeypatch.setattr(thumbnail_http, "download_thumbnail", partial(_serve, urls))
    return urls


def test_a_card_asks_for_the_small_picture_once(asked, tmp_path):
    entry = {"id": VID, "thumbnail": f"https://i.ytimg.com/vi/{VID}/hq720.jpg?sqp=x&rs=y"}
    assert not thumbnail.has_card_picture(VID)
    path = thumbnail.card_picture(VID, entry)
    assert path == thumbnail.card_picture(VID, entry) == tmp_path / f"{VID}.card.jpg"
    assert asked == [f"https://i.ytimg.com/vi/{VID}/mqdefault.jpg"] and thumbnail.has_card_picture(VID)
    thumbnail.ensure_thumb_jpeg(VID, entry)
    assert asked[1:] == [entry["thumbnail"]], "the detail pane still gets the large one"
    assert not list(tmp_path.glob(".*")), "no half-written file is left"


def test_a_card_takes_the_large_picture_when_it_is_there(asked, tmp_path):
    Image.new("RGB", (8, 8)).save(tmp_path / f"{VID}.jpg")
    assert thumbnail.card_picture(VID, {"id": VID}) == tmp_path / f"{VID}.jpg"
    assert asked == []


def test_nobody_is_asked_about_a_file_or_a_folder(asked):
    assert thumbnail.card_picture("local:x", {"id": "local:x"}) is None
    assert thumbnail.card_picture("__playlist__1", {"thumbnail": "https://x/y.jpg"}) is None
    assert thumbnail.card_picture("d", {"_is_folder": True, "thumbnail": "https://x/y.jpg"}) is None
    assert asked == []


@pytest.mark.parametrize(("url", "small"), [
    ("https://yt3.ggpht.com/abc=s900-c-k-c0x00ffffff-no-rj", "https://yt3.ggpht.com/abc=s176-c-k-c0x00ffffff-no-rj"),
    ("https://i9.ytimg.com/s_p/PL1/mqdefault.jpg?sqp=x", "https://i9.ytimg.com/s_p/PL1/mqdefault.jpg?sqp=x"),
    (f"https://i.ytimg.com/vi_webp/{VID}/maxresdefault.webp", f"https://i.ytimg.com/vi/{VID}/mqdefault.jpg"),
])
def test_the_small_address(url, small):
    assert thumbnail.small_thumb_url({"thumbnail": url}) == small


def test_the_queue_hands_out_in_order_and_forgets_what_was_left():
    queue = PictureQueue()
    queue.replace([job("a"), job("b"), job("c")])
    assert queue.open_lanes(2) == 2 and queue.open_lanes(2) == 0
    assert queue.take().key.vid == "a"
    queue.replace([job("x"), job("y")])
    assert queue.take().key.vid == "x", "b and c belong to a page that was left"
    assert queue.take(Key("a", 20, 5)).key.vid == "y"


def test_an_id_is_never_with_two_lanes():
    queue = PictureQueue()
    queue.replace([job("a"), job("a", 21)])
    assert queue.open_lanes(4) == 2
    first = queue.take()
    assert queue.take() is None
    assert queue.take(first.key).key == Key("a", 21, 5)


def test_a_lane_that_ends_leaves_no_job_behind():
    queue = PictureQueue()
    queue.replace([job("a")])
    assert queue.open_lanes(4) == 1
    taken = queue.take()
    queue.add([job("b")])
    assert queue.open_lanes(4) == 1
    assert queue.take(taken.key, leave=True) is None
    assert queue.take().key.vid == "b"
    assert queue.take(Key("b", 20, 5)) is None
    queue.add([job("c")])
    assert queue.open_lanes(4) == 1
