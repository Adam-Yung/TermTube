"""Classic without pages in every kind of list: filter, marks, day labels, removing, the queue, channels, Settings."""

import datetime
from functools import partial

import pytest

from src import history
from src.innertube import ChannelPage
from src.tests.fakes import goto_setting
from src.tests.tui.history_list import cursor_id
from src.tests.tui.pageless import (
    SIZE_IDS,
    SIZES,
    drawn,
    entries,
    fits,
    ids,
    line,
    offline,
    seeded,
    selected_top,
    shown,
)
from src.tests.tui.waits import settle, until
from src.tui.audio_controller import AudioController
from src.tui.screens.channel_screen import ChannelScreen
from src.tui.screens.settings_screen import SettingsScreen
from src.tui.widgets.card_list import CardListPanel
from src.tui.widgets.library_rail import LibraryRail
from src.tui.widgets.pageless_list import PagelessList
from src.tui.widgets.video_list import HeaderListItem, VideoListPanel


@pytest.fixture
def app(app, monkeypatch, temp_history, temp_playlists):
    offline(monkeypatch)
    app.config._data["pageless"] = True
    return app


async def test_marks_and_the_filter_work_on_the_moving_list(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        await pilot.press("m", "m", *"jjjjjjjjjj")
        await fits(pilot, panel)
        assert [r.entry["id"] for r in drawn(panel) if r.marked] == [v for v in ids(2) if v in shown(panel)]
        assert line(panel) == "13 of 100  ·  2 marked"
        await pilot.press("f", *"v 57")
        await until(pilot, lambda: panel.filter_active and shown(panel)[0] == ids(100)[57])
        await fits(pilot, panel)
        assert "of 100 match" in line(panel)
        await pilot.press("escape")
        await fits(pilot, panel)
        assert cursor_id(panel) == ids(100)[57] and len(panel.marked_entries()) == 2
        await pilot.press("f", *"zzzzqqqq")
        await until(pilot, lambda: not drawn(panel))
        assert panel.selected_entry is None and line(panel) == "0 of 100 match  ·  2 marked"
        await pilot.press("escape")
        await fits(pilot, panel)


def _watched(count):
    noon = datetime.datetime.combine(datetime.date.today(), datetime.time(12)).timestamp()
    return [e | {"watched_at": noon - (i // 5) * 86400} for i, e in enumerate(entries(count))]


@pytest.mark.parametrize("size", SIZES[:4], ids=SIZE_IDS[:4])
async def test_history_names_each_day_without_spending_a_line(app, monkeypatch, size):
    monkeypatch.setattr(history, "all_entries", lambda: _watched(40))
    async with app.run_test(size=size) as pilot:
        await settle(app, pilot)
        await pilot.press("f4")
        panel = app.screen._list()
        await until(pilot, lambda: panel.loaded_count == 40)
        await fits(pilot, panel)
        first = [row.query_one("Static").visual.plain.split("\n")[0] for row in drawn(panel)]
        assert first[0].endswith("  Today") and first[5].endswith("  Yesterday")
        assert not first[1].endswith("Today") and not panel._lv.query(HeaderListItem)
        await pilot.press(*"jjjjjjjjjjjjj")
        await fits(pilot, panel)
        top = drawn(panel)[0]
        assert top.label and top.query_one("Static").visual.plain.split("\n")[0].endswith(top.label)
        assert line(panel) == "14 of 40"


async def test_removing_and_undoing_in_history_keep_the_place(app, monkeypatch):
    for entry in reversed(entries(40)):
        history.add(entry)
    async with app.run_test(size=(120, 40)) as pilot:
        await settle(app, pilot)
        await pilot.press("f4")
        panel = app.screen._list()
        await until(pilot, lambda: panel.loaded_count == 40)
        await pilot.press(*"jjjjjjjjjj")
        await fits(pilot, panel)
        order, gone, top = panel.visible_ids(), cursor_id(panel), selected_top(panel)
        await pilot.press("D", "y")
        await until(pilot, lambda: panel.loaded_count == 39)
        await fits(pilot, panel)
        assert cursor_id(panel) == order[order.index(gone) + 1] and selected_top(panel) == top
        await pilot.press("u")
        await until(pilot, lambda: cursor_id(panel) == gone)
        await fits(pilot, panel)
        assert panel.visible_ids() == order


async def test_h_on_the_first_screen_moves_to_the_side_list(app, monkeypatch):
    monkeypatch.setattr(history, "all_entries", lambda: _watched(60))
    async with app.run_test(size=(120, 40)) as pilot:
        await settle(app, pilot)
        await pilot.press("f4")
        panel = app.screen._list()
        await until(pilot, lambda: panel.loaded_count == 60)
        await pilot.press("l", "h")
        assert panel.list_has_focus() and not panel.can_go_prev()
        await pilot.press("h")
        assert isinstance(app.focused, LibraryRail)


@pytest.mark.parametrize("size", [(80, 24), (120, 41)], ids=["80x24", "120x41"])
async def test_the_queue_moves_and_removes_tracks_under_a_steady_cursor(app, monkeypatch, size):
    monkeypatch.setattr(AudioController, "_launch_worker", lambda *a, **k: None)
    monkeypatch.setattr("src.tui.audio_controller.cleanup_ipc", lambda path: None)
    async with app.run_test(size=size) as pilot:
        await settle(app, pilot)
        app.audio._play_pending, app.audio._entry = True, entries(1, "p")[0]
        app.audio._queue = entries(40, "q")
        await pilot.press("q")
        panel = app.screen._list()
        await until(pilot, lambda: cursor_id(panel) == ids(1, "p")[0])
        await fits(pilot, panel)
        assert drawn(panel)[0].playing
        await pilot.press(*"jjjjjjjjjj")
        await fits(pilot, panel)
        moved, top = cursor_id(panel), selected_top(panel)
        await pilot.press("J", "J")
        await until(pilot, lambda: app.audio.queue[11]["id"] == moved)
        await fits(pilot, panel)
        assert cursor_id(panel) == moved and selected_top(panel) == top
        await pilot.press("D")
        await until(pilot, lambda: len(app.audio.queue) == 39)
        await fits(pilot, panel)
        assert cursor_id(panel) == ids(40, "q")[12]
        await pilot.press("u")
        await until(pilot, lambda: cursor_id(panel) == moved)


async def test_a_channel_page_goes_on_into_its_next_batches(app, monkeypatch):
    monkeypatch.setattr(ChannelScreen, "_load_channel_info", lambda self: None)
    pages = {"": ChannelPage(entries(60, "c"), "T1"), "T1": ChannelPage(entries(60, "d"), "")}
    asked = []
    monkeypatch.setattr("src.innertube.fetch_channel_page", partial(_channel_page, pages, asked))
    async with app.run_test(size=(120, 40)) as pilot:
        app.push_screen(ChannelScreen("https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw", "Chan"))
        await pilot.pause()
        panel = app.screen._list()
        await until(pilot, lambda: panel.loaded_count == 60)
        await fits(pilot, panel)
        assert asked == [""]
        for _ in range(45):
            await pilot.press("j")
        await until(pilot, lambda: panel.loaded_count == 120)
        await fits(pilot, panel)
        assert asked == ["", "T1"] and cursor_id(panel) == ids(60, "c")[45]


def _channel_page(pages, asked, _channel, _tab="videos", token="", **_):
    asked.append(token)
    return pages[token]


async def _change(pilot, screen, key, *picks):
    """Open Settings, change one setting with the keyboard and close it."""
    await pilot.press("comma")
    await until(pilot, lambda: isinstance(pilot.app.screen, SettingsScreen))
    goto_setting(pilot.app.screen, key)
    await pilot.press("enter")
    await pilot.pause()
    await pilot.press(*picks, "escape")
    await until(pilot, lambda: pilot.app.screen is screen)


async def test_going_through_all_looks_and_back_keeps_the_video_the_marks_and_the_filter(app):
    app.config._data["pageless"] = False
    async with app.run_test(size=(120, 40)) as pilot:
        await settle(app, pilot)
        screen = app.screen
        await until(pilot, lambda: screen._list().loaded_count == 100)
        assert type(screen._list()) is VideoListPanel
        await pilot.press("l", "j", "m", "f", *"h 1", "enter")
        await until(pilot, lambda: screen._list().filter_active)
        await pilot.press("j", "j")
        await pilot.pause()
        chosen, held = cursor_id(screen._list()), screen._list().visible_ids()
        for look, setting in [
            (PagelessList, ["pageless"]), (CardListPanel, ["look", "j", "enter"]),
            (PagelessList, ["look", "k", "enter"]),
            (VideoListPanel, ["pageless"]),
        ]:
            await _change(pilot, screen, *setting)
            await until(pilot, lambda look=look: type(screen._list()) is look and cursor_id(screen._list()))
            await settle(app, pilot)
            panel = screen._list()
            assert cursor_id(panel) == chosen and chosen in [e["id"] for e in panel.shown_entries]
            assert panel.filter_active and panel.visible_ids() == held and len(panel.marked_entries()) == 1
            assert panel.list_has_focus() and screen._detail().current_id == chosen
        await pilot.press("escape")
        await pilot.pause()
        assert len(panel.visible_ids()) == 100


async def test_the_queue_page_has_no_pages_while_the_other_lists_are_modern(app):
    app.config._data["look"] = "modern"
    async with app.run_test(size=(120, 40)) as pilot:
        await settle(app, pilot)
        assert type(app.screen._list()) is CardListPanel
        app.audio._queue = entries(5, "q")
        await pilot.press("q")
        await until(pilot, lambda: type(app.screen._list()) is PagelessList)
