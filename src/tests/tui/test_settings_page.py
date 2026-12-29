"""The Settings page as a page: the side menu, moving between the panes, the search, what a row shows, the mouse."""

import pytest
from textual.geometry import Offset

from src import history
from src.tests.fakes import goto_setting, silence_detail_workers
from src.tui.screens.main_screen import MainScreen
from src.tui.screens.settings_screen import SettingsScreen
from src.tui.settings_fields import FIELDS, SECTIONS, Field
from src.tui.widgets.settings_rows import SettingRow
from src.tui.widgets.video_list import VideoListPanel

SIZE = (110, 50)
ACCENTS = {"crimson": "#FF4444", "amber": "#E8820C", "ocean": "#0EA5E9", "midnight": "#A855F7"}


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr("src.history.HISTORY_PATH", tmp_path / "history.json")
    monkeypatch.setattr("src.tui.settings_fields.detect_installed_browsers", lambda: [])
    silence_detail_workers(monkeypatch)


async def open_settings(app, pilot) -> SettingsScreen:
    app.push_screen(SettingsScreen())
    await pilot.pause(0.3)
    return app.screen


def shown(screen) -> list[Field]:
    """The settings on the page, those the cursor skips included."""
    return [row.fld for row in screen._list.query(SettingRow) if row.region.height]


def value(row) -> str:
    return str(row.query_one(".settings-value").content)


def note(row) -> str:
    return str(row.query_one(".settings-note").content)


def in_section(section) -> list[Field]:
    return [f for f in FIELDS if f.section == section]


async def test_moving_in_the_menu_shows_each_section_at_once(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        assert screen._menu.has_focus
        for n, section in enumerate(SECTIONS):
            assert shown(screen) == in_section(section) and in_section(section)
            assert screen._menu.highlighted_child.section == section
            await pilot.press("j" if n % 2 else "down")
            await pilot.pause()
        assert shown(screen) == in_section(SECTIONS[-1])  # the end of the menu is the end
        await pilot.press("g")
        await pilot.pause()
        assert shown(screen) == in_section(SECTIONS[0])


@pytest.mark.parametrize("into", ["l", "right", "tab", "enter", "space"])
@pytest.mark.parametrize("back", ["h", "left", "tab", "shift+tab"])
async def test_keys_move_between_the_menu_and_the_settings(app, into, back):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        await pilot.press("j", into)
        await pilot.pause()  # focus() lands a callback later, and Enter goes through a message first
        assert screen._list.has_focus and screen._list.highlighted_child.fld is in_section(SECTIONS[1])[0]
        await pilot.press(back)
        await pilot.pause()
        assert screen._menu.has_focus and screen._menu.highlighted_child.section == SECTIONS[1]


async def test_the_cursor_skips_what_cannot_be_changed_and_stays_in_the_section(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        goto_setting(screen, "browser")
        await pilot.press("k")
        assert screen._list.highlighted_child.fld.key == "browser"
        await pilot.press("j")
        assert screen._list.highlighted_child.fld.key == "cookie_prewarm"
        await pilot.press("j")
        assert screen._list.highlighted_child.fld.key == "cookie_prewarm"
        await pilot.press("k", "G")
        assert screen._list.highlighted_child.fld.key == "cookie_prewarm"


async def test_shift_h_and_l_change_the_section_from_the_settings(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        await pilot.press("l", "L")
        await pilot.pause()
        assert shown(screen) == in_section(SECTIONS[1]) and screen._list.has_focus
        await pilot.press("H", "H")
        await pilot.pause()
        assert shown(screen) == in_section(SECTIONS[-1])


async def test_escape_from_either_pane_goes_back_to_the_page_it_was_opened_from(app):
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause(0.3)
        assert isinstance(app.screen, MainScreen)
        focused = app.screen.focused
        for keys in ([], ["l"]):
            await pilot.press("comma")
            await pilot.pause(0.2)
            assert isinstance(app.screen, SettingsScreen) and app.screen.region.size == app.size
            await pilot.press(*keys, "escape")
            await pilot.pause(0.2)
            assert isinstance(app.screen, MainScreen) and app.screen.focused is focused


async def test_a_row_says_what_it_does_and_when_it_differs_from_the_default(app):
    app.config.set("history_max", 100)
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        marks = {str(item.query_one("Static").content) for item in screen._menu.children}
        assert "History & search •" in marks and "Cache" in marks
        row = goto_setting(screen, "history_max")
        assert value(row) == "100 • default: 500" and "from 50 to 5000" in note(row)
        await pilot.press("backspace")
        await pilot.pause()
        assert value(row) == "500" and "Back to the default." in note(row)
        assert "History & search" in {str(item.query_one("Static").content) for item in screen._menu.children}
        await pilot.press("j", "k")
        await pilot.pause()
        assert note(row) == row.fld.note


async def test_backspace_in_the_menu_changes_nothing(app):
    app.config.set("theme", "ocean")
    async with app.run_test(size=SIZE) as pilot:
        await open_settings(app, pilot)
        await pilot.press("backspace")
        assert app.config.theme == "ocean"


async def test_find_lists_matches_from_every_section_and_escape_returns(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        await pilot.press("j", "slash", *"folder")
        await pilot.pause()
        keys = [f.key for f in shown(screen)]
        assert keys[0] == "video_dir" and {"audio_dir", "local_show_hidden"} <= set(keys) and "theme" not in keys
        await pilot.press("enter", "enter")
        row = screen._list.highlighted_child
        assert row.fld.key == "video_dir" and row.editor.has_focus
        await pilot.press("escape")
        assert screen._list.has_focus and [f.key for f in shown(screen)] == keys
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen and shown(screen) == in_section(SECTIONS[1]) and screen._menu.has_focus


async def test_find_says_when_nothing_matches(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        await pilot.press("slash", *"zzz")
        await pilot.pause()
        message = screen.query_one("#settings-no-match")
        assert shown(screen) == [] and message.region.height and 'No setting matches "zzz".' in str(message.content)
        await pilot.press("enter")
        assert screen._find.has_focus
        await pilot.press("backspace", "backspace", "backspace")
        await pilot.pause()
        assert shown(screen) == in_section(SECTIONS[0]) and not message.region.height


async def test_typing_never_reaches_the_page_or_app_keys(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        typed = ["comma", "question_mark", "slash", "q", "h", "l", "H", "L", "g", "j", "space"]
        await pilot.press("slash", *typed)
        assert screen._find.value == ",?/qhlHLgj " and app.screen is screen
        await pilot.press("escape")
        row = goto_setting(screen, "video_format")
        await pilot.press("enter")
        row.editor.value = ""
        await pilot.press(*typed, "tab", "down", "up", "left", "backspace")
        await pilot.pause()
        assert row.editor.value == ",?/qhlHLg " and row.editor.has_focus and app.screen is screen
        await pilot.press("ctrl+c")
        await pilot.pause()
    assert not app.is_running


async def test_an_armed_clear_is_dropped_by_leaving_the_row_for_the_menu(app):
    history.add({"id": "abc12345678", "title": "T", "uploader": "U"})
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        row = goto_setting(screen, "clear_history")
        assert row.has_class("-danger") and "asks first" in value(row)
        await pilot.press("enter", "h", "l", "enter")
        await pilot.pause()
        assert history.all_entries() and "again to confirm" in note(screen._list.highlighted_child)
        await pilot.press("h")
        await pilot.pause()
        assert note(row) == row.fld.note and not screen.query(".-armed")


async def test_the_mouse_picks_a_section_changes_a_setting_and_places_the_text_cursor(app):
    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        await pilot.click(screen._menu.children[1])
        await pilot.pause(0.1)
        assert shown(screen) == in_section(SECTIONS[1])
        row = next(r for r in screen._list.query(SettingRow) if r.fld.key == "prefer_av1")
        await pilot.click(row)
        await pilot.pause(0.1)
        assert app.config.prefer_av1 is True
        row = next(r for r in screen._list.query(SettingRow) if r.fld.key == "sponsorblock.categories")
        await pilot.click(row)
        await pilot.pause(0.1)
        assert row.editor.has_focus
        row.editor.value = "intro"
        await pilot.click(row.editor, offset=Offset(2, 0))
        await pilot.pause(0.1)
        assert row.editor.has_focus and row.editor.value == "intro" and row.editor.cursor_position == 2
        await pilot.click(screen._menu.children[1])
        await pilot.pause(0.1)
        assert not row.has_class("-editing") and app.config.sponsorblock_categories == ["sponsor", "selfpromo"]


async def test_losing_the_terminal_focus_keeps_a_half_typed_value(app):
    from textual.events import AppBlur, AppFocus

    async with app.run_test(size=SIZE) as pilot:
        screen = await open_settings(app, pilot)
        row = goto_setting(screen, "video_dir")
        await pilot.press("enter")
        row.editor.value = "/half"
        app.post_message(AppBlur())
        await pilot.pause()
        app.post_message(AppFocus())
        await pilot.pause()
        assert row.has_class("-editing") and row.editor.has_focus and row.editor.value == "/half"


@pytest.mark.parametrize("theme", ACCENTS)
async def test_a_theme_change_restyles_this_page_and_the_one_underneath(app, theme):
    app.config.set("theme", "ocean" if theme == "crimson" else "crimson")
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause(0.3)
        main = app.screen
        main.query_one(VideoListPanel).replace_entries([{"id": "abc12345678", "title": "T", "uploader": "Chan"}])
        await pilot.pause(0.2)
        screen = await open_settings(app, pilot)
        row = goto_setting(screen, "theme")
        await pilot.pause()
        screen._commit(row, theme)
        await pilot.pause(0.2)
        assert screen.query_one("#settings-title").styles.color.hex == ACCENTS[theme]
        assert row.styles.border_left[1].hex == ACCENTS[theme]
        await pilot.press("escape")
        await pilot.pause(0.2)
        assert app.screen is main
        highlighted = main.query_one("#list-view").highlighted_child
        assert highlighted.styles.border_left[1].hex == ACCENTS[theme]


@pytest.mark.parametrize("size", [(80, 24), (120, 40), (180, 50)])
async def test_every_section_shows_whole_text_at_every_size(app, size):
    from src.tests.tui.layout_harness import _text_problem

    app.config.set("video_dir", "/a/rather/long/folder/name/that/does/not/fit/on/one/line/of/the/page")
    async with app.run_test(size=size) as pilot:
        screen = await open_settings(app, pilot)
        for section in SECTIONS:
            screen._show_section(section)
            await pilot.pause()
            texts = [w for w in screen.query("#settings-main Static") if w.region.area]
            assert not [p for p in map(_text_problem, texts) if p]
            assert all(w.region.right <= size[0] for w in texts)
        for key in ("j", "l", "slash"):
            await pilot.press(key)
            await pilot.pause()
            assert screen.query_one("#settings-hint").region.height == 1
