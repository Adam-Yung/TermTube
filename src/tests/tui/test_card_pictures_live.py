"""Pictures of the cards in the running app: which are asked for and when, and what is written to the terminal."""

import threading

import pytest
from PIL import Image
from textual.drivers.headless_driver import HeadlessDriver
from textual.geometry import Region

from src.tests.tui.test_modern_look import opened
from src.tests.tui.waits import until
from src.tui import card_art, card_pictures
from src.tui.widgets.card_picture import CardPicture


class Pictures:
    """Stands in for the file and the network behind ``thumbnail.card_picture``; ``gate`` holds its answers back."""

    def __init__(self, path) -> None:
        self.path, self.asked, self.gate = path, [], threading.Event()
        self.busy = self.most = 0
        self.lock = threading.Lock()
        self.gate.set()

    def find(self, vid, entry, **_):
        with self.lock:
            self.asked.append(vid)
            self.busy += 1
            self.most = max(self.most, self.busy)
        self.gate.wait(10)
        with self.lock:
            self.busy -= 1
        return self.path


@pytest.fixture
def pictures(tmp_path, monkeypatch):
    path = tmp_path / "picture.png"
    Image.new("RGB", (320, 180), "#336699").save(path)
    source = Pictures(path)
    monkeypatch.setattr("src.ui.thumbnail.card_picture", source.find)
    yield source
    source.gate.set()


def drawn(panel, cards: int | None = None) -> bool:
    shown = panel._lv.query(CardPicture)[:cards or len(panel._rows)]
    return all(picture._art is not None for picture in shown)


@pytest.mark.asyncio
async def test_this_page_first_then_the_next_a_few_at_a_time(modern, pictures):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        held = panel.visible_ids()
        await until(pilot, lambda: len(pictures.asked) == 24)
        assert set(pictures.asked[:16]) == set(held[:16]) and set(pictures.asked[16:]) == set(held[16:24])
        assert pictures.most <= card_pictures.LANES
        await until(pilot, lambda: drawn(panel))
        await pilot.press("w")
        await until(pilot, lambda: len(pictures.asked) == 36)
        assert drawn(panel, 12) and len(set(pictures.asked)) == 36, "page 2 was ready, and nothing is asked for twice"
        await pilot.press("W")
        await pilot.pause(0.3)
        assert drawn(panel) and len(pictures.asked) == 36


@pytest.mark.asyncio
async def test_a_page_that_was_left_is_not_loaded(modern, pictures):
    async with modern.run_test(size=(80, 36)) as pilot:
        panel = await opened(modern, pilot)
        await until(pilot, lambda: len(pictures.asked) >= 12)
        seen = len(pictures.asked)
        pictures.gate.clear()
        await pilot.press("w")
        await until(pilot, lambda: len(pictures.asked) == seen + card_pictures.LANES)
        await pilot.press("w", "w", "w")
        last = {entry["id"] for entry in panel.shown_entries}
        pictures.gate.set()
        await until(pilot, lambda: drawn(panel))
        asked_later = pictures.asked[seen + card_pictures.LANES:]
        assert last <= set(asked_later), "the page on screen goes before what was waiting"
        assert set(asked_later[:len(last)]) == last


@pytest.mark.asyncio
async def test_a_missing_picture_leaves_a_sign_and_is_tried_again_after_a_reload(modern, pictures):
    good, pictures.path = pictures.path, None
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        await until(pilot, lambda: _has_sign(panel._lv.picture(0)))
        pictures.path = good
        await pilot.press("r")
        await until(pilot, lambda: panel._rows and drawn(panel))


def _has_sign(picture: CardPicture) -> bool:
    return any("▶" in line.text for line in picture.render_lines(picture.size.region))


def _pixels(monkeypatch, protocol: str) -> list[str]:
    """Pretend the terminal shows images of this kind; returns what is written to it from now on."""
    sent = []
    monkeypatch.setattr(card_art, "cell_pixels", lambda: (10, 20))
    monkeypatch.setattr(card_pictures, "pixel_images_enabled", lambda config: True)
    monkeypatch.setattr(card_pictures, "pixel_protocol", lambda: protocol)
    monkeypatch.setattr(HeadlessDriver, "is_headless", property(lambda self: False))
    monkeypatch.setattr(HeadlessDriver, "write", lambda self, data: sent.append(data))
    return sent


@pytest.mark.asyncio
@pytest.mark.parametrize(("protocol", "image"), [("kitty", "\x1b_G"), ("sixel", "\x1bP")])
async def test_a_cursor_move_sends_no_picture_again(modern, pictures, monkeypatch, protocol, image):
    sent = _pixels(monkeypatch, protocol)
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        await until(pilot, lambda: len(pictures.asked) == 24 and drawn(panel))
        await until(pilot, lambda: "".join(sent).count(image) >= 12)
        await pilot.pause(0.3)
        await pilot.press("l")  # Textual still redraws the whole grid once after its first layout
        await pilot.pause(0.2)
        sent.clear()
        await pilot.press("j", "l", "h", "k")
        await until(pilot, lambda: sent)
        await pilot.pause(0.2)
        assert image not in "".join(sent)
    if protocol == "kitty":
        assert "".join(sent).count("a=d") == 24, "every image is freed when the app closes"


@pytest.mark.asyncio
async def test_a_dialog_covers_pictures_and_closing_it_brings_them_back(modern, pictures, monkeypatch):
    _pixels(monkeypatch, "sixel")
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        home = modern.screen
        await until(pilot, lambda: drawn(panel) and len(_sixels(panel)) == 12)
        await pilot.press("question_mark")
        await until(pilot, lambda: modern.screen is not home)
        await pilot.pause()
        assert drawn(panel) and not _sixels(panel), "a sixel would be written over the dialog"
        await pilot.press("escape")
        await until(pilot, lambda: modern.screen is home and len(_sixels(panel)) == 12)


def _sixels(panel) -> list:
    pictures = list(panel._lv.query(CardPicture))[:len(panel._rows)]
    lines = [line for picture in pictures for line in picture.render_lines(picture.size.region)]
    return [s for line in lines for s in line if s.control and "\x1bP" in s.text]


@pytest.mark.asyncio
async def test_a_sixel_the_window_cuts_off_holds_only_the_rows_that_show(modern, pictures, monkeypatch):
    _pixels(monkeypatch, "sixel")
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        await until(pilot, lambda: drawn(panel))
        cut = panel._lv.picture(panel._fit.capacity)
        visible = panel._lv.size.height - panel._fit.cell(panel._fit.capacity)[1]
        assert 0 < visible < panel._fit.art[1] and cut._art.sixel_rows == visible
        lines = cut.render_lines(Region(0, 0, cut.size.width, visible))
        assert len(lines) == visible and any("\x1bP" in part.text for part in lines[-1])


@pytest.mark.asyncio
async def test_a_step_on_the_same_grid_leaves_its_picture_requests_alone(modern, pictures, monkeypatch):
    monkeypatch.setattr(card_pictures, "FETCH_DWELL_S", 60)
    probes = []
    monkeypatch.setattr("src.ui.thumbnail.has_card_picture", probes.append)
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        timer = panel._pictures._dwell
        assert timer and probes
        probes.clear()
        panel.step(1, 0)
        assert not probes and panel._pictures._dwell is timer


@pytest.mark.asyncio
async def test_leaving_a_grid_cancels_its_pending_pictures(modern, pictures, monkeypatch):
    monkeypatch.setattr(card_pictures, "FETCH_DWELL_S", 60)
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        assert panel._pictures._dwell
        panel.clear_and_set_loading()
        assert panel._pictures._dwell is None


@pytest.mark.asyncio
async def test_a_disk_picture_still_being_drawn_at_dwell_is_made_once(modern, pictures, monkeypatch):
    monkeypatch.setattr("src.ui.thumbnail.has_card_picture", lambda vid: True)
    pictures.gate.clear()
    async with modern.run_test(size=(120, 50)) as pilot:
        try:
            await until(pilot, lambda: len(pictures.asked) == card_pictures.LANES)
            panel = modern.screen._list()
            await until(pilot, lambda: panel._pictures._dwell is None)
        finally:
            pictures.gate.set()
        await modern.workers.wait_for_complete()
        assert len(pictures.asked) == len(set(pictures.asked))


@pytest.mark.asyncio
async def test_a_new_address_during_a_missing_picture_gets_a_turn(modern, pictures):
    pictures.gate.clear()
    pictures.path = None
    async with modern.run_test(size=(120, 50)) as pilot:
        try:
            await until(pilot, lambda: pictures.asked)
            panel = modern.screen._list()
            vid = pictures.asked[0]
            row = panel._items_by_id[vid].entry
            panel.update_entry_by_id(vid, {**row, "thumbnail": "https://i.ytimg.com/new.jpg"})
        finally:
            pictures.gate.set()
        await modern.workers.wait_for_complete()
        assert pictures.asked.count(vid) == 2
