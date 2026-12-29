"""Classic without pages: one continuous list, the selected video at a steady place, nothing lost on the way."""

import threading
from functools import partial

import pytest
from textual import events

from src.tests.tui.history_list import cursor_id
from src.tests.tui.pageless import (
    SIZE_IDS,
    SIZES,
    FeedStub,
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
from src.tests.tui.waits import until
from src.tui.screens.main_screen import MainScreen
from src.tui.widgets.list_pages import _MAX_ENTRIES_IN_MEMORY
from src.tui.widgets.position_rail import PositionRail


@pytest.fixture
def app(app, monkeypatch, temp_history, temp_playlists):
    offline(monkeypatch)
    app.config._data["pageless"] = True
    return app


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
async def test_a_screenful_down_and_up_skips_no_video_and_ends_at_both_edges(app, size):
    async with app.run_test(size=size) as pilot:
        panel = await seeded(app, pilot, 60)
        seen = shown(panel)
        while shown(panel)[-1] != ids(60)[-1]:
            await pilot.press("l")
            await fits(pilot, panel)
            fresh = [vid for vid in shown(panel) if vid not in seen]
            assert fresh and cursor_id(panel) in shown(panel)
            seen += fresh
        assert seen == ids(60)
        await pilot.press("l")
        assert cursor_id(panel) == ids(60)[-1]
        back = shown(panel)
        while panel.can_go_prev():
            await pilot.press("pageup")
            await fits(pilot, panel)
            back = [vid for vid in shown(panel) if vid not in back] + back
        assert back == ids(60)


async def test_the_selected_video_stays_at_one_place_and_slides_to_the_edges(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 40)
        assert selected_top(panel) == 0
        tops = []
        for _ in range(39):
            await pilot.press("j")
            await fits(pilot, panel)
            tops.append(selected_top(panel))
        assert tops == sorted(tops)
        steady = max(set(tops), key=tops.count)
        assert tops.count(steady) > 20
        assert tops[-1] + panel._lv.highlighted_child.region.height == panel._lv.content_region.height
        assert len(shown(panel)) > 12, "more videos than the 9 of a page"
        await pilot.press("k")
        assert cursor_id(panel) == ids(40)[38] and shown(panel)[-1] == ids(40)[-1]


async def test_g_and_end_go_to_the_ends_and_the_footer_counts(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        assert line(panel) == "1 of 100"
        for key, where in (("G", 99), ("g", 0), ("end", 99), ("home", 0), ("down", 1), ("up", 0)):
            await pilot.press(key)
            await fits(pilot, panel)
            assert cursor_id(panel) == ids(100)[where] and line(panel) == f"{where + 1} of 100"


async def test_the_wheel_moves_the_cursor_and_the_rail_jumps(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        app.config.set("scroll_speed", "fast")
        for _ in range(3):
            await pilot._post_mouse_events([_scroll("Down")], panel._lv, offset=(5, 5))
        await pilot.pause()
        assert cursor_id(panel) == ids(100)[3]
        await pilot._post_mouse_events([_scroll("Up")], panel._lv, offset=(5, 5))
        await pilot.pause()
        assert cursor_id(panel) == ids(100)[2]
        rail = panel.query_one(PositionRail)
        await pilot.click(rail, offset=(0, panel._lv.size.height))  # its last line beside the rows
        await until(pilot, lambda: cursor_id(panel) == ids(100)[-1])
        await pilot.click(rail, offset=(0, 1))
        await until(pilot, lambda: cursor_id(panel) == ids(100)[0])


def _scroll(direction):
    return getattr(events, f"MouseScroll{direction}")


@pytest.mark.parametrize("line_of", [1, 30], ids=["above", "below"])
async def test_a_click_selects_the_row_where_it_is_and_a_second_opens_it(app, monkeypatch, line_of):
    opened = []
    monkeypatch.setattr(MainScreen, "_activate_entry", lambda self, entry: opened.append(entry["id"]))
    async with app.run_test(size=(120, 41)) as pilot:
        panel = await seeded(app, pilot)
        await pilot.press("l")
        await fits(pilot, panel)
        before = shown(panel)
        clicked = next(r for r in drawn(panel) if r.region.contains(5, panel._lv.region.y + line_of)).entry["id"]
        await pilot.click(panel._lv, offset=(5, line_of))
        await until(pilot, lambda: cursor_id(panel) == clicked)
        await fits(pilot, panel)
        assert shown(panel) == before and not opened
        await pilot.click(panel._lv, offset=(5, line_of))
        await until(pilot, lambda: opened == [clicked])
        for _ in range(12):  # the next steps bring the cursor back to its place
            await pilot.press("j")
        await fits(pilot, panel)
        assert panel._place == panel._frame.slot


async def test_resizing_keeps_the_video_its_place_and_the_marks_and_fetches_nothing(app, monkeypatch):
    asked = []
    monkeypatch.setattr(MainScreen, "_request_extension", lambda self, **k: asked.append(k))
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        wanted = ids(100)[60]
        panel.load_page(1, focus_id=None)
        panel._go(60, panel._frame.slot)
        await pilot.press("M")
        await fits(pilot, panel)
        marked = {e["id"] for e in panel.marked_entries()}
        assert marked == set(shown(panel))
        monkeypatch.setattr(MainScreen, "_focus_video", lambda self, entry: asked.append(entry["id"]))
        asked.clear()
        for size in [(80, 24), (180, 50), (70, 9), (101, 33), (200, 60), (120, 40)]:
            await pilot.resize_terminal(*size)
            await fits(pilot, panel)
            assert cursor_id(panel) == wanted and panel._place == panel._frame.slot
        assert {e["id"] for e in panel.marked_entries()} == marked and asked == []


async def test_more_rows_go_on_below_without_moving_the_view(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 40)
        await pilot.press("G")
        await fits(pilot, panel)
        before, top = shown(panel), selected_top(panel)
        panel.show_next_page_loading()
        panel.set_progress("loading 80 more…")
        await pilot.pause()
        assert shown(panel) == before and "loading 80 more…" in line(panel) and not panel.is_loading
        panel.append_pages(entries(80, start=40), show=True)
        await fits(pilot, panel)
        assert shown(panel) == before and selected_top(panel) == top and line(panel).startswith("40 of 120")
        await pilot.press("j")
        await fits(pilot, panel)
        assert cursor_id(panel) == ids(120)[40]


def _note_request(asked, panel, *, show):
    asked.append((cursor_id(panel), show))


async def test_more_is_asked_for_ahead_of_the_end_and_once_more_on_the_last_video(app, monkeypatch):
    asked = []
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot)
        app.screen._current_tab, app.screen._feed_cursor = "home", None
        monkeypatch.setattr(app.screen, "_request_extension", partial(_note_request, asked, panel))
        for _ in range(99):
            await pilot.press("j")
        await pilot.pause()
        ahead = [vid for vid, show in asked if not show]
        assert ahead and ids(100).index(ahead[0]) < 100 - len(shown(panel)), "asked before the end is on screen"
        assert len(ahead) <= 4, "once a screenful, not once a row"
        assert asked[-1] == (ids(100)[-1], True)
        count = len(asked)
        await pilot.press("j", "j")
        assert len(asked) == count, "holding j at the end does not ask again and again"
        await pilot.press("l")
        assert len(asked) == count + 1


@pytest.mark.parametrize("error", [None, RuntimeError("offline")], ids=["arrives", "fails"])
async def test_waiting_at_the_end_keeps_the_list_and_the_cursor(app, error):
    gate = threading.Event()
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, 30)
        app.screen._feed_cursor = FeedStub(gate, error)
        await pilot.press("G")
        await until(pilot, lambda: "loading" in line(panel))
        await pilot.press("k", "k")
        where = cursor_id(panel)
        gate.set()
        await until(pilot, lambda: panel.loaded_count == 70 or (error and "loading" not in line(panel)))
        await fits(pilot, panel)
        assert cursor_id(panel) == where == ids(30)[27]


async def test_the_memory_bound_drops_the_start_without_moving_the_view(app):
    async with app.run_test(size=(120, 40)) as pilot:
        panel = await seeded(app, pilot, _MAX_ENTRIES_IN_MEMORY)
        await pilot.press("G", "k", "k")
        await fits(pilot, panel)
        before, top = shown(panel), selected_top(panel)
        panel.add_entries(entries(80, "w"))
        await fits(pilot, panel)
        assert panel.loaded_count <= _MAX_ENTRIES_IN_MEMORY and ids(1)[0] not in panel.seen_ids
        assert shown(panel) == before and selected_top(panel) == top
        assert line(panel).startswith("598 of 680")
        await pilot.press("g")
        await fits(pilot, panel)
        assert not panel.can_go_prev() and shown(panel)[0] == panel.visited_entries()[0]["id"]
