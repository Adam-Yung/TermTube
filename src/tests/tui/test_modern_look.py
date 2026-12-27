"""The Modern look: a page of cards fills its box, the keys walk through it, and the rest works as in Classic."""

import pytest
from textual.geometry import Offset

from src.tests.fakes import goto_setting
from src.tests.tui.layout_harness import audit_screen
from src.tests.tui.waits import settle, until
from src.tui import looks
from src.tui.screens.settings_screen import SettingsScreen
from src.tui.widgets.card_list import CardListPanel

SIZES = [(80, 24), (100, 30), (120, 40), (180, 50), (61, 19), (137, 33)]


@pytest.fixture(autouse=True)
def no_pictures(monkeypatch):
    """Every picture is missing: none of these tests is about them."""
    monkeypatch.setattr("src.ui.thumbnail.card_picture", lambda *a, **k: None)


@pytest.fixture
def modern(main_app):
    main_app.config.set("look", "modern")
    main_app.config.set("card_size", "compact")  # the grids the tests count on
    return main_app


async def opened(app, pilot, tab: str | None = None) -> CardListPanel:
    if tab:
        await pilot.press(tab)
    await until(pilot, lambda: app.screen._list().selected_entry and not app.screen._list_is_filling())
    await settle(app, pilot)
    return app.screen._list()


def ids(panel) -> list[str]:
    return [entry["id"] for entry in panel.shown_entries]


def place(panel) -> tuple[int, int]:
    return divmod(panel._lv.index, panel._fit.cols)


def fit_problems(app) -> list[str]:
    """What breaks the rule that cards, pictures and words fill the page and stay inside it."""
    panel, grid = app.screen._list(), app.screen._list()._lv
    # The bar of tabs is wider than 74 columns in every look.
    problems = audit_screen(app.screen, dialog=None) if app.size.width >= 80 else []
    if (grid.fit.xs[-1], grid.fit.ys[-1]) != grid.size or grid.max_scroll_y:
        problems.append(f"a grid of {grid.fit} in {grid.size}")
    if panel.current_page < panel.total_pages and len(panel.shown_entries) != grid.fit.capacity:
        problems.append("a page before the last one is not full")
    for index in range(len(grid.cards)):
        x, y, width, height = grid.fit.cell(index)
        card, picture = grid.region.offset + (x, y), grid.picture(index)
        if (picture.region.offset, picture.size) != (card + (1, 0), grid.fit.picture(index)):
            problems.append(f"picture {index} at {picture.region}")
    lines = [grid.render_line(y) for y in range(grid.size.height)]
    problems += [f"line {y}: {line.cell_length}" for y, line in enumerate(lines) if line.cell_length != grid.size.width]
    return problems


@pytest.mark.asyncio
@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("tab", ["f1", "f2", "f4", "f5"])
async def test_every_page_fills_its_box(modern, size, tab):
    async with modern.run_test(size=size) as pilot:
        await opened(modern, pilot, tab)
        await until(pilot, lambda: not fit_problems(modern))
        await pilot.press("G")
        await pilot.pause()
        assert fit_problems(modern) == []


@pytest.mark.asyncio
async def test_the_keys_walk_through_the_cards_and_turn_the_page_at_the_edge(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot)
        cols, rows = panel._fit.cols, panel._fit.rows
        assert (cols, rows, panel.total_pages) == (5, 3, 3) and place(panel) == (0, 0)
        await pilot.press("k", "h")
        assert (panel.current_page, place(panel)) == (1, (0, 0)), "nothing before the first card"
        await pilot.press("l", "right", "j", "down")
        assert place(panel) == (2, 2)
        await pilot.press("j")
        assert (panel.current_page, place(panel)) == (2, (0, 2)), "down from the last row: same column"
        await pilot.press("up")
        assert (panel.current_page, place(panel)) == (1, (2, 2))
        await pilot.press("l", "l", "l")
        assert (panel.current_page, place(panel)) == (2, (2, 0)), "right from the last column: same row"
        await pilot.press("left")
        assert (panel.current_page, place(panel)) == (1, (2, 4))
        await pilot.press("w")
        assert (panel.current_page, place(panel)) == (2, (2, 4)), "a whole page keeps the place"
        await pilot.press("pagedown")
        assert (panel.current_page, place(panel)) == (3, (1, 4)), "ten videos are left: the nearest card"
        await pilot.press("W", "pageup", "pageup")
        assert panel.current_page == 1
        await pilot.press("G")
        assert panel.current_page == 3 and panel.selected_entry["id"] == panel.visible_ids()[-1]
        await pilot.press("g")
        assert (panel.current_page, place(panel)) == (1, (0, 0))


@pytest.mark.asyncio
async def test_in_a_short_last_row_down_goes_to_the_last_card(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot, "f4")
        await pilot.press("l", "l", "l", "j", "j")
        assert panel._lv.index == 11
        await pilot.press("l", "j")
        assert panel._lv.index == 11, "there is no page after it"


@pytest.mark.asyncio
async def test_the_mouse_selects_opens_and_turns_the_page(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot)
        x, y, _, _ = panel._fit.cell(6)
        place_of_7th = Offset(x + 3, y + 1)
        await pilot.click(panel._lv, offset=place_of_7th)
        await until(pilot, lambda: panel._lv.index == 6)
        assert modern.screen._list() is panel
        await pilot.click(panel._lv, offset=place_of_7th)
        await until(pilot, lambda: type(modern.screen).__name__ == "VideoActionModal")
        await pilot.press("escape")
        await pilot._post_mouse_events([_wheel()], widget=panel._lv, offset=place_of_7th)
        await until(pilot, lambda: panel.current_page == 2)


def _wheel():
    from textual.events import MouseScrollDown

    return MouseScrollDown


@pytest.mark.asyncio
async def test_enter_opens_the_menu_and_the_area_below_follows_the_cursor(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("l")
        await until(pilot, lambda: modern.screen._detail().current_id == panel.selected_entry["id"])
        words = str(modern.screen.query_one("#card-info").content)
        assert "column 1" in " ".join(words.split()) and "1.2M views" in words and "d d d" in words
        await pilot.press("enter")
        await until(pilot, lambda: type(modern.screen).__name__ == "VideoActionModal")


@pytest.mark.asyncio
async def test_details_that_arrive_late_move_no_line(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot, "f5")
        entry, detail = panel.selected_entry, modern.screen._detail()
        before = str(modern.screen.query_one("#card-info").content).split("\n")
        assert "Loading" in before[-1]
        detail.refresh_metadata({**entry, "description": "first line\n\nsecond line", "view_count": 5})
        after = str(modern.screen.query_one("#card-info").content).split("\n")
        assert (after[:2], after[3:-2]) == (before[:2], before[3:-1]) and "5 views" in after[2]
        assert "first line" in after[-2] and "second line" in after[-1]
        detail.refresh_metadata(entry)
        assert str(modern.screen.query_one("#card-info").content).split("\n") == before[:-1]


@pytest.mark.asyncio
async def test_marks_filter_remove_and_undo_work_on_cards(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot, "f4")
        before = panel.visible_ids()
        assert len(before) == 12
        await pilot.press("m", "m")
        assert len(panel.marked_entries()) == 2 and panel._lv.index == 2
        assert [card.marked for card in panel._rows][:3] == [True, True, False]
        assert panel._rows[0].labels.top.startswith("●")
        await pilot.press("D")
        await pilot.pause()
        prompt = modern.screen.query_one("#ab-prompt")
        assert prompt.display and "Remove 2 items?" in str(prompt.content) and prompt.region.height
        await pilot.press("y")
        await until(pilot, lambda: panel.visible_ids() == before[2:])
        await pilot.press("u")
        await until(pilot, lambda: panel.visible_ids() == before)
        await pilot.press("f", *"copes 3", "enter")
        await until(pilot, lambda: panel.filter_active)
        await pilot.press("escape")
        await until(pilot, lambda: panel.visible_ids() == before)


@pytest.mark.asyncio
async def test_a_history_day_is_named_on_its_first_card(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot, "f4")
        assert [bool(card.day) for card in panel._rows] == [True] + [False] * (len(panel._rows) - 1)
        assert panel._rows[0].day == "Today"


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(120, 40), (80, 24)], ids=str)
async def test_the_player_has_a_place_and_moves_nothing(modern, size):
    async with modern.run_test(size=size) as pilot:
        panel = await opened(modern, pilot)
        bar, cards = modern.screen._detail().action_bar, panel._fit
        bar.set_player_mode({"title": "A track", "uploader": "Someone"}, queue_len=2)
        bar.update_progress(61, 600, False)
        await pilot.pause()
        line = modern.screen.query_one("#np-title-line")
        assert "A track" in str(line.content) and line.region.height == 1
        if size[0] >= 100:
            assert "Someone" in str(line.content), "whose track is playing"
        assert bar.region.contains_region(line.region) and panel._fit == cards
        if bar.size.height < 4:
            assert "1:01  /  10:00" in str(line.content)
        bar.set_actions_mode()
        await pilot.pause()
        assert modern.screen.query_one("#ab-actions").region.height


@pytest.mark.asyncio
async def test_a_resize_keeps_the_video_and_every_row(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("w", "l", "j")
        chosen, held = panel.selected_entry["id"], panel.visible_ids()
        for size in [(80, 24), (200, 60), (100, 30), (120, 40)]:
            await pilot.resize_terminal(*size)
            await until(pilot, lambda: not fit_problems(modern))
            assert panel.selected_entry["id"] == chosen and panel.visible_ids() == held
            assert modern.screen._detail().current_id == chosen


@pytest.mark.asyncio
async def test_there_and_back_through_settings_keeps_what_was_chosen(modern):
    modern.config.set("look", "classic")
    async with modern.run_test(size=(120, 40)) as pilot:
        await opened(modern, pilot)
        await pilot.press("j", "m", "j")
        for look, panel_type in ((1, CardListPanel), (0, None)):
            screen, old = modern.screen, modern.screen._list()
            chosen, held = old.selected_entry["id"], old.visible_ids()
            await pilot.press("comma")
            await until(pilot, lambda: isinstance(modern.screen, SettingsScreen))
            goto_setting(modern.screen, "look")
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("j" if look else "k", "enter")
            await until(pilot, lambda want=look: modern.config.look == ("classic", "modern")[want])
            await pilot.press("escape")
            await until(pilot, lambda s=screen, o=old: modern.screen is s and s._list() is not o)
            await settle(modern, pilot)
            panel = modern.screen._list()
            assert isinstance(panel, CardListPanel) == (panel_type is CardListPanel)
            assert panel.selected_entry["id"] == chosen and panel.visible_ids() == held
            assert len(panel.marked_entries()) == 1


@pytest.mark.asyncio
async def test_left_from_the_first_card_goes_to_the_side_list(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot, "f5")
        await pilot.press("k")
        assert panel.list_has_focus()
        await pilot.press("h")
        await until(pilot, lambda: modern.screen._rail().has_focus)
        await pilot.press("l")
        await until(pilot, lambda: panel.list_has_focus())


@pytest.mark.asyncio
async def test_a_page_of_channels_is_made_of_low_cards(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot, "f2")
        assert panel._fit.tiles and panel._fit.capacity > 8
        assert "123K subscribers" in panel._lv.render_line(2).text
        assert modern.screen._look == looks.MODERN and not modern.screen._detail().action_bar.display


@pytest.mark.asyncio
async def test_a_theme_change_repaints_the_cursor(modern):
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("comma")
        await until(pilot, lambda: isinstance(modern.screen, SettingsScreen))
        modern.config.set("theme", "ocean")
        modern.screen._apply_theme()
        await pilot.press("escape")
        await until(pilot, lambda: modern.screen._list() is panel)
        await pilot.pause()
        bar = next(s for s in modern.screen._compositor.render_strips()[panel._lv.region.y + 1] if s.text == "▐")
        assert bar.style.color.triplet.hex == "#0ea5e9"


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(80, 24), (99, 30), (120, 40)], ids=str)
async def test_a_removal_question_shows_its_answers(modern, size):
    question = 'Delete "An ordinary length video title that goes" (video 5 B)?   v video / a audio / b both / N cancel'
    async with modern.run_test(size=size) as pilot:
        await opened(modern, pilot)
        bar = modern.screen._detail().action_bar
        bar.show_prompt(question)
        await pilot.pause()
        shown = bar.query_one("#ab-prompt").region.intersection(bar.region)
        strips = modern.screen._compositor.render_strips()
        words = " ".join(
            "".join(part.text for part in strips[y])[shown.x:shown.right] for y in range(shown.y, shown.bottom)
        )
        assert "N cancel" in " ".join(words.split())
        bar.clear_prompt()
        await pilot.pause()
        assert not bar.has_class("-asking")



@pytest.mark.asyncio
async def test_brackets_from_outside_are_shown_literally(modern, monkeypatch):
    title, channel = "Lofi [bold] mix [/]", "Girl [live]"
    row = {"id": "br000000001", "title": title, "uploader": channel, "channel": channel, "duration": 100}
    monkeypatch.setattr("src.ytdlp.fetch_page_batch", lambda *a, **k: [dict(row)])
    async with modern.run_test(size=(180, 50)) as pilot:
        await opened(modern, pilot)
        bar = modern.screen._detail().action_bar
        bar.set_player_mode({"title": "A [b] track", "uploader": channel}, queue_len=0)
        bar.update_progress(1, 600, False)
        await pilot.pause()
        screen = "\n".join("".join(part.text for part in strip) for strip in modern.screen._compositor.render_strips())
        assert screen.count("Lofi [bold] mix [/]") >= 2, "on the card and in the information area"
        assert f"A [b] track · {channel}" in screen


@pytest.mark.asyncio
async def test_the_card_size_setting_changes_the_grid_when_settings_closes(modern):
    modern.config.set("card_size", "comfortable")
    async with modern.run_test(size=(120, 40)) as pilot:
        panel = await opened(modern, pilot)
        comfortable, chosen = panel._fit.capacity, panel.selected_entry["id"]
        await pilot.press("comma")
        await until(pilot, lambda: isinstance(modern.screen, SettingsScreen))
        goto_setting(modern.screen, "card_size")
        await pilot.press("enter")
        await pilot.pause()
        await pilot.press("j", "enter")
        await until(pilot, lambda: modern.config.card_size == "compact")
        await pilot.press("escape")
        await until(pilot, lambda: modern.screen._list() is panel and panel._fit.capacity > comfortable)
        assert panel.selected_entry["id"] == chosen
