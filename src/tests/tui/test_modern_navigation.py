"""The keys in the Modern look: the cards read like text, and the grid moves by rows under the selected one."""

import pytest

from src.tests.tui.test_modern_look import at, ids, opened, place, top
from src.tests.tui.waits import until
from src.tui.widgets.card_picture import CardPicture

pytestmark = pytest.mark.usefixtures("no_pictures")


@pytest.mark.asyncio
async def test_left_and_right_read_on_across_the_rows(modern):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        assert (panel._fit.cols, panel._fit.rows) == (4, 3)
        await pilot.press("k", "h")
        assert at(panel) == 0, "nothing before the first card"
        await pilot.press("l", "l", "l", "right")
        assert (at(panel), place(panel), top(panel)) == (4, (1, 0), 0), "on to the next row"
        await pilot.press("h")
        assert (at(panel), place(panel)) == (3, (0, 3)), "and back"
        await pilot.press("l", "j")
        assert (at(panel), place(panel), top(panel)) == (8, (1, 0), 1), "the grid moves one row, not the cursor"
        footer = str(modern.screen.query_one("#list-page-indicator").render())
        assert footer.startswith(f"9 of {len(panel.visible_ids())}")
        await pilot.press("up")
        assert (at(panel), place(panel), top(panel)) == (4, (1, 0), 0)
        await pilot.press("G")
        await pilot.pause()
        assert at(panel) == len(panel.visible_ids()) - 1 and place(panel)[0] == 2
        await pilot.press("l")
        assert at(panel) == len(panel.visible_ids()) - 1
        await pilot.press("g")
        await pilot.pause()
        assert (at(panel), top(panel)) == (0, 0)


@pytest.mark.asyncio
@pytest.mark.parametrize(("height", "rows", "allowed"), [(40, 2, {0}), (50, 3, {1}), (60, 4, {1, 2})])
async def test_the_selected_card_stays_off_the_outer_rows(modern, height, rows, allowed):
    async with modern.run_test(size=(120, height)) as pilot:
        panel = await opened(modern, pilot)
        assert panel._fit.rows == rows
        last_top = panel._row_count() - rows
        seen = set()
        for key in ["j"] * (panel._row_count() - 1) + ["k"] * (panel._row_count() - 1):
            await pilot.press(key)
            seen.add(top(panel))
            if 0 < top(panel) < last_top:
                assert place(panel)[0] in allowed
        assert at(panel) == 0 and seen == set(range(last_top + 1))


@pytest.mark.asyncio
async def test_a_whole_screen_turns_without_skipping_a_video(modern):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("l", "j")
        seen, chosen = set(ids(panel)), at(panel)
        await pilot.press("w")
        assert (at(panel), place(panel)) == (chosen + panel._fit.capacity, (1, 1)), "the place on screen is kept"
        seen |= set(ids(panel))
        await pilot.press("pagedown", "pagedown", "pagedown", "pagedown")
        assert at(panel) // 4 == panel._row_count() - 1 and at(panel) % 4 == 1
        for _ in range(4):
            await pilot.press("W")
        await pilot.press("pageup")
        assert at(panel) == 1 and top(panel) == 0 and seen == set(panel.visible_ids()[:24])


@pytest.mark.asyncio
async def test_only_a_move_of_the_grid_redraws_pictures(modern, monkeypatch):
    async with modern.run_test(size=(120, 50)) as pilot:
        await opened(modern, pilot)
        await pilot.press("j")
        drawn = []
        monkeypatch.setattr(CardPicture, "refresh", lambda picture, *a, **k: drawn.append(picture))
        await pilot.press("l", "l", "h")
        assert not drawn
        await pilot.press("j")
        assert drawn


@pytest.mark.asyncio
async def test_rows_that_arrive_below_leave_the_cursor_where_it_is(modern):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("G")
        await pilot.pause()
        held = (panel.selected_entry["id"], place(panel), top(panel))
        panel.append_pages([{"id": f"late{n:07}", "title": "late"} for n in range(8)], True)
        await pilot.pause()
        assert (panel.selected_entry["id"], place(panel), top(panel)) == held
        await pilot.press("j")
        assert panel.selected_entry["id"].startswith("late") and place(panel)[0] == 1


@pytest.mark.asyncio
async def test_the_end_of_the_list_asks_for_more_once(modern, monkeypatch):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        asked = []
        monkeypatch.setattr(modern.screen, "_on_past_last_page", lambda: asked.append(at(panel)))
        await pilot.press(*["j"] * (panel._row_count() + 5))
        await pilot.pause()
        assert len(asked) == 1


@pytest.mark.asyncio
async def test_down_above_a_short_last_row_goes_to_its_last_card(modern):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot, "f4")
        await pilot.press("D", "y")
        await until(pilot, lambda: len(panel.visible_ids()) == 11)
        await pilot.press("l", "l", "l", "j", "j")
        assert at(panel) == 10
        await pilot.press("j")
        assert at(panel) == 10


@pytest.mark.asyncio
async def test_a_day_is_named_where_it_starts_and_on_the_first_card_of_the_grid(modern):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        later = set(panel.visible_ids()[6:])
        panel.set_view_options(group_by=lambda entry: "Monday" if entry["id"] in later else "Tuesday")
        panel.load_page(1)
        assert {index: card.day for index, card in enumerate(panel._rows) if card.day} == {0: "Tuesday", 6: "Monday"}
        await pilot.press("j", "j")
        assert top(panel) == 1
        assert {index: card.day for index, card in enumerate(panel._rows) if card.day} == {0: "Tuesday", 2: "Monday"}


@pytest.mark.asyncio
async def test_pictures_are_wanted_on_screen_then_below_then_above_all_at_one_size(modern, monkeypatch):
    async with modern.run_test(size=(118, 50)) as pilot:
        panel = await opened(modern, pilot)
        cols, size, held = panel._fit.cols, panel._fit.capacity, panel.visible_ids()
        wanted = []
        monkeypatch.setattr(panel._pictures, "want", wanted.append)
        for keys in (["j", "j"], ["G"]):
            await pilot.press(*keys)
            await pilot.pause()
            start = panel._first
            near = [*held[start:start + 2 * size], *held[start - cols:start]]
            assert [job.key.vid for job in wanted[-1]] == near
            assert {(job.key.cols, job.key.rows) for job in wanted[-1]} == {panel._fit.picture(0)}


@pytest.mark.asyncio
async def test_the_cut_off_row_is_not_counted_and_a_click_brings_it_in(modern):
    async with modern.run_test(size=(120, 50)) as pilot:
        panel = await opened(modern, pilot)
        grid = panel._lv
        assert panel._fit.drawn > panel._fit.capacity == len(panel.shown_entries) < len(grid.cards)
        x, y, _, _ = panel._fit.cell(panel._fit.capacity + 1)
        assert y < grid.size.height < y + panel._fit.cell(0)[3], "it is cut off"
        await pilot.click(grid, offset=(x + 3, y))
        await pilot.pause()
        assert at(panel) == panel._fit.capacity + 1
        assert panel._fit.ys[place(panel)[0] + 1] <= grid.size.height, "the selected card is whole"
