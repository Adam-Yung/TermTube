"""A page of the video list is exactly what is on screen: it fills the list, never scrolls, never wraps, and a change of
height cuts the pages again without losing the selected video."""

import threading
from functools import partial, partialmethod

import pytest
from rich.cells import cell_len
from textual.screen import Screen

from src import history
from src.innertube import ChannelPage
from src.tests.fakes import silence_detail_workers, silence_empty_feed_modal
from src.tests.tui.history_list import cursor_id, rows
from src.tests.tui.layout_data import LONG
from src.tests.tui.waits import settle, until
from src.tui.audio_controller import AudioController
from src.tui.screens.channel_screen import ChannelScreen
from src.tui.screens.main_screen import MainScreen
from src.tui.widgets.list_pages import _MAX_ENTRIES_IN_MEMORY
from src.tui.widgets.video_list import HeaderListItem, VideoListItem, VideoListPanel

SIZES = [(80, 24), (100, 30), (120, 40), (160, 50), (80, 12), (70, 9)]
SIZE_IDS = [f"{w}x{h}" for w, h in SIZES]
DAY = 86400


def entries(count, prefix="v"):
    return [
        {"id": f"{prefix}{i:09d}", "title": f"{prefix} {i} {LONG}", "uploader": "A Channel With A Long Name Indeed",
         "duration": 3700, "view_count": 1_234_567, "upload_date": "20250101",
         "watched_at": 1_760_000_000 - i * DAY // 3}
        for i in range(count)
    ]


@pytest.fixture(autouse=True)
def quiet(monkeypatch, temp_history, temp_playlists):
    silence_detail_workers(monkeypatch)
    silence_empty_feed_modal(monkeypatch)
    monkeypatch.setattr("src.ytdlp.fetch_page_batch", lambda *a, **k: entries(100, "h"))


def fit_problems(panel) -> list[str]:
    """What breaks the rule for the page on screen; empty when it holds."""
    lv, shown = panel._lv, rows(panel)
    area = lv.content_region
    problems = [f"{len(lv.children)} children for {len(shown)} rows"] if len(shown) != len(panel.shown_entries) else []
    if lv.max_scroll_y or lv.scroll_y or lv.show_vertical_scrollbar:
        problems.append(f"scrolls: {lv.max_scroll_y} {lv.scroll_y}")
    used = sum(child.outer_size.height for child in lv.children)
    if panel.current_page < panel.total_pages and used != area.height:
        problems.append(f"a full page uses {used} of {area.height} rows")
    if panel._list_height() != area.height:
        problems.append(f"cut for {panel._list_height()} rows, the list has {area.height}")
    for child in lv.children:
        if not area.contains_region(child.region) or not child.region.height:
            problems.append(f"{child} {child.region} not inside {area}")
        text = child.query_one("Static")
        lines = text.visual.plain.split("\n")
        if len(lines) > text.size.height or any(cell_len(line) > text.size.width for line in lines):
            problems.append(f"{lines} do not fit {text.size}")
    return problems


async def fits(pilot, panel):
    """Wait for the layout to follow, then hold the page to the rule.

    Twice: a slow machine delivers a resize after the first check passed, and new rows have no size for one refresh.
    """
    for _ in range(2):
        await until(pilot, lambda: panel.selected_entry and not fit_problems(panel))
        await pilot.pause()
    await until(pilot, lambda: not fit_problems(panel))


async def seeded(app, pilot, count=100):
    await settle(app, pilot)
    panel = app.screen.query_one(VideoListPanel)
    panel.clear_and_set_loading()
    panel.add_entries(entries(count))
    panel.load_page(1)
    await fits(pilot, panel)
    return panel


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
async def test_every_page_is_exactly_what_is_on_screen(app, size):
    async with app.run_test(size=size) as pilot:
        panel = await seeded(app, pilot, 60)
        seen = []
        while True:
            seen += [r.entry["id"] for r in rows(panel)]
            if not panel.can_go_next():
                break
            panel.load_page(panel.current_page + 1)
            await fits(pilot, panel)
        assert seen == [e["id"] for e in entries(60)]
        assert 3 <= min(r.outer_size.height for r in rows(panel)) or panel._lv.size.height < 6
        assert max(r.outer_size.height for r in rows(panel)) <= 5


async def test_a_short_last_page_keeps_the_heights_of_a_full_one(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 11)
        full = [r.outer_size.height for r in rows(panel)]
        panel.load_page(2)
        await fits(pilot, panel)
        assert [r.outer_size.height for r in rows(panel)] == full[: 11 - len(full)]


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
async def test_history_pages_with_day_headers_fit(app, monkeypatch, size):
    monkeypatch.setattr(history, "all_entries", lambda: entries(40))
    async with app.run_test(size=size) as pilot:
        await settle(app, pilot)
        app.screen.query_one("#nav-tabs").active = "history"
        panel = app.screen.query_one(VideoListPanel)
        await until(pilot, lambda: panel.loaded_count == 40)
        await settle(app, pilot)
        await fits(pilot, panel)
        assert isinstance(panel._lv.children[0], HeaderListItem) or panel._lv.size.height < 3
        await pilot.press("l")
        await until(pilot, lambda: panel.current_page == 2)
        await fits(pilot, panel)
        assert cursor_id(panel) == rows(panel)[0].entry["id"]
        assert isinstance(panel._lv.children[0], HeaderListItem) or panel._lv.size.height < 3
        await pilot.press("G")
        await until(pilot, lambda: cursor_id(panel) == entries(40)[-1]["id"])
        await fits(pilot, panel)


async def test_resizing_keeps_the_selected_video_the_marks_and_every_row(app, monkeypatch):
    asked = []
    monkeypatch.setattr(MainScreen, "_request_extension", lambda self, **k: asked.append(k))
    monkeypatch.setattr(MainScreen, "_focus_video", lambda self, entry: asked.append(entry["id"]))
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        ids = [e["id"] for e in entries(100)]
        panel.set_playing(ids[20])
        panel.load_page(panel.page_of(ids[20]), focus_id=ids[20])
        await until(pilot, lambda: cursor_id(panel) == ids[20])
        panel.mark_page()
        await pilot.pause()
        marked, visited = set(panel._marked), len(panel.all_unseen_entries())
        asked.clear()
        for size in [(80, 24), (160, 50), (70, 9), (100, 30), (200, 60), (120, 39), (120, 40)]:
            await pilot.resize_terminal(*size)
            await fits(pilot, panel)
            assert cursor_id(panel) == ids[20] and panel.list_has_focus()
            row = next(r for r in rows(panel) if r.entry["id"] == ids[20])
            assert row.has_class("-highlight") and row.marked and row.playing
            assert [e["id"] for e in panel.visited_entries()] == ids and panel._marked == marked
            assert panel.shown_entries[0]["id"] == ids[panel._pages[panel.current_page].start]
        assert asked == []  # no fetch, and the detail panel is not loaded again for the same video
        assert len(panel.all_unseen_entries()) <= visited


async def test_a_resize_near_the_end_of_home_does_not_fetch(app, monkeypatch):
    asked = []
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 30)
        app.screen._current_tab = "home"
        monkeypatch.setattr(MainScreen, "_request_extension", lambda self, **k: asked.append(k))
        for size in [(80, 24), (200, 60), (120, 40)]:
            await pilot.resize_terminal(*size)
            await fits(pilot, panel)
        assert asked == []
        await pilot.press("l")
        assert asked == [{"show": False}]


async def test_a_burst_of_resizes_ends_on_the_selected_video(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        wanted = entries(100)[33]["id"]
        panel.load_page(panel.page_of(wanted), focus_id=wanted)
        for height in (39, 31, 22, 47, 12, 33):  # the cursor of the load above is not even placed yet
            await pilot.resize_terminal(110, height)
        await until(pilot, lambda: cursor_id(panel) == wanted)
        await fits(pilot, panel)


async def test_the_filter_bar_and_the_debug_log_take_their_rows_from_the_page(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        wanted = entries(100)[25]["id"]
        panel.load_page(panel.page_of(wanted), focus_id=wanted)
        await fits(pilot, panel)
        before = [r.entry["id"] for r in rows(panel)]
        await pilot.press("f")
        await fits(pilot, panel)
        assert cursor_id(panel) == wanted and panel._filter_bar.has_focus
        await pilot.press("2", "5")
        await until(pilot, lambda: panel.filter_active)
        await fits(pilot, panel)
        await pilot.press("escape")
        await until(pilot, lambda: not panel._filter_bar.display)
        await fits(pilot, panel)
        app.screen.action_toggle_log()
        await until(pilot, lambda: len(rows(panel)) < len(before))
        await fits(pilot, panel)
        kept = cursor_id(panel)
        app.screen.action_toggle_log()
        await until(pilot, lambda: len(rows(panel)) == len(before))
        await fits(pilot, panel)
        assert cursor_id(panel) == kept


async def test_closing_an_unused_filter_restores_the_page(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        before = [(r.entry["id"], r.outer_size.height) for r in rows(panel)]
        for close in ("escape", "enter"):
            await pilot.press("f")
            await fits(pilot, panel)
            await pilot.press(close)
            await until(pilot, lambda: not panel._filter_bar.display)
            await fits(pilot, panel)
            assert [(r.entry["id"], r.outer_size.height) for r in rows(panel)] == before


async def test_later_batches_fill_the_page_on_screen_under_the_same_cursor(app, monkeypatch):
    focused = []
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 4)
        await pilot.press("j", "j")
        monkeypatch.setattr(MainScreen, "_focus_video", lambda self, entry: focused.append(entry["id"]))
        chosen = rows(panel)[2]
        for extra in (3, 1, 40, 80):
            panel.add_entries(entries(panel.loaded_count + extra))  # the ids already held are dropped
            await fits(pilot, panel)
            assert panel._lv.highlighted_child is chosen and panel.current_page == 1
        assert focused == [] and panel.loaded_count == 128
        sizes = [len(page.heights) for page in panel._pages.values()]
        assert set(sizes[:-1]) == {panel.page_size}


def _feed_in_two_steps(release, *_, on_first_batch, **__):
    on_first_batch(entries(15, "h"))
    release.wait(10)
    return entries(80, "h")


async def test_home_shows_its_first_rows_and_fills_the_page_when_the_rest_arrives(app, monkeypatch):
    release = threading.Event()
    monkeypatch.setattr("src.ytdlp.fetch_page_batch", partial(_feed_in_two_steps, release))
    async with app.run_test(size=(200, 80)) as pilot:  # room for more than the first batch
        panel = app.screen.query_one(VideoListPanel)
        await until(pilot, lambda: len(rows(panel)) == 15 and panel.selected_entry)
        await pilot.press("j")
        release.set()
        await until(pilot, lambda: panel.loaded_count == 80)
        await fits(pilot, panel)
        assert len(rows(panel)) == panel.page_size > 15 and cursor_id(panel) == entries(2, "h")[1]["id"]


def _record_page(panel, drawn, real, page_num, page):
    drawn.append(len(page.heights))
    real(panel, page_num, page)


async def test_the_first_show_is_not_cut_twice(app, monkeypatch):
    drawn, real = [], VideoListPanel._page_on_screen
    monkeypatch.setattr(VideoListPanel, "_page_on_screen", partialmethod(_record_page, drawn, real))
    async with app.run_test(size=(120, 40)) as pilot:
        await settle(app, pilot)
        panel = app.screen.query_one(VideoListPanel)
        await fits(pilot, panel)
        assert set(drawn) == {panel.page_size}


async def test_an_extension_lands_on_its_first_new_row(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 12)
        panel.load_page(panel.total_pages, cursor="last")
        panel.show_next_page_loading()
        await pilot.resize_terminal(120, 30)  # while the user waits
        await pilot.pause()
        assert panel.is_loading and panel.current_page == panel.total_pages + 1
        panel.append_pages(entries(30, "w"), show=True)
        await fits(pilot, panel)
        assert cursor_id(panel) == entries(1, "w")[0]["id"] and not panel.is_loading


async def test_a_long_feed_drops_its_start_and_keeps_its_page_numbers(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, _MAX_ENTRIES_IN_MEMORY)
        panel.load_page(panel.total_pages, cursor="last")
        await fits(pilot, panel)
        page, wanted = panel.current_page, cursor_id(panel)
        panel.add_entries(entries(80, "w"))
        await fits(pilot, panel)
        assert panel.loaded_count <= _MAX_ENTRIES_IN_MEMORY and panel.first_page > 1
        assert panel.current_page == page and cursor_id(panel) == wanted
        assert panel.can_go_prev() and entries(1)[0]["id"] not in panel.seen_ids
        await pilot.press("g")
        await until(pilot, lambda: panel.current_page == panel.first_page)
        await fits(pilot, panel)
        assert not panel.can_go_prev()


async def test_rows_ahead_of_the_cursor_are_never_dropped(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 700)
        assert panel.loaded_count == 700 and panel.first_page == 1


@pytest.mark.parametrize("size", SIZES[:5], ids=SIZE_IDS[:5])
async def test_the_channel_page_and_its_continuation_fit(app, monkeypatch, size):
    monkeypatch.setattr(ChannelScreen, "_load_channel_info", lambda self: None)
    pages = {"": ChannelPage(entries(30, "c"), "T1"), "T1": ChannelPage(entries(30, "d"), "")}
    monkeypatch.setattr("src.innertube.fetch_channel_page", lambda cid, tab="videos", token="", **_: pages[token])
    async with app.run_test(size=size) as pilot:
        app.push_screen(ChannelScreen("https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw", "Chan"))
        await pilot.pause()
        panel = app.screen.query_one(VideoListPanel)
        await until(pilot, lambda: panel.loaded_count == 60)
        await fits(pilot, panel)
        assert panel.total_pages == -(-60 // panel.page_size)
        await pilot.press("G")
        await until(pilot, lambda: cursor_id(panel) == entries(30, "d")[-1]["id"])
        await fits(pilot, panel)


@pytest.mark.parametrize("size", SIZES[:5], ids=SIZE_IDS[:5])
async def test_the_queue_page_fits_and_follows_a_resize(app, monkeypatch, size):
    monkeypatch.setattr(AudioController, "_launch_worker", lambda *a, **k: None)
    monkeypatch.setattr("src.tui.audio_controller.cleanup_ipc", lambda path: None)
    async with app.run_test(size=size) as pilot:
        await settle(app, pilot)
        app.audio._play_pending, app.audio._entry = True, entries(1, "p")[0]
        app.audio._queue = entries(40, "q")
        await pilot.press("q")
        panel = app.screen.query_one(VideoListPanel)
        await until(pilot, lambda: cursor_id(panel) == entries(1, "p")[0]["id"])
        await fits(pilot, panel)
        await pilot.press("G")
        await until(pilot, lambda: cursor_id(panel) == entries(40, "q")[-1]["id"])
        await pilot.press("K")
        await until(pilot, lambda: app.audio.queue[-2]["id"] == entries(40, "q")[-1]["id"])
        await pilot.resize_terminal(110, 33)
        await fits(pilot, panel)
        assert cursor_id(panel) == entries(40, "q")[-1]["id"]


def _record_paint(screen, painted, real):
    visible = screen._compositor.visible_widgets
    if screen is screen.app.screen:  # not Textual's empty default screen behind it
        painted.append(sum(isinstance(widget, VideoListItem) for widget in visible))
    real(screen)


async def test_no_blank_page_is_painted_between_two_pages(app, monkeypatch):
    painted, real = [], Screen._compositor_refresh
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        wanted = entries(100)[33]["id"]
        panel.load_page(panel.page_of(wanted), focus_id=wanted)
        await fits(pilot, panel)
        monkeypatch.setattr(Screen, "_compositor_refresh", partialmethod(_record_paint, painted, real))
        for size in [(120, 30), (120, 40), (120, 33)]:
            await pilot.resize_terminal(*size)
            await fits(pilot, panel)
        await pilot.press("l")
        await until(pilot, lambda: cursor_id(panel) != wanted)
        await fits(pilot, panel)
        assert painted and min(painted) >= 5
