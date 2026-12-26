"""The Settings page: values, inline editing with refusals, reset, reload from disk, clear actions."""

import sys
import time

import pytest
import yaml

from src.terminals import Terminal
from src.tests.fakes import goto_setting as goto
from src.tests.fakes import silence_detail_workers
from src.tui.screens.quality_modal import QualityModal
from src.tui.screens.settings_screen import SettingsScreen
from src.tui.widgets.settings_rows import SettingRow


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr("src.history.HISTORY_PATH", tmp_path / "history.json")
    silence_detail_workers(monkeypatch)
    monkeypatch.setattr("src.browsers.detect_installed_browsers", lambda: [{"name": "firefox", "label": "Firefox"}])
    monkeypatch.setattr("src.tui.settings_fields.detect_installed_browsers",
                        lambda: [{"name": "firefox", "label": "Firefox"}])


async def open_settings(app, pilot) -> SettingsScreen:
    app.push_screen(SettingsScreen())
    await pilot.pause(0.3)
    return app.screen


def said(screen) -> str:
    """The line under the setting the cursor is on: its explanation or the answer to the last key."""
    return str(screen._list.highlighted_child.query_one(".settings-note").content)


def on_disk(app) -> dict:
    return yaml.safe_load(app.config.path.read_text(encoding="utf-8"))


async def test_booleans_toggle_with_enter_and_space_and_persist(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "sponsorblock.enabled")
        await pilot.press("enter")
        assert app.config.sponsorblock_enabled is False
        assert on_disk(app)["sponsorblock"]["enabled"] is False
        await pilot.press("space")
        assert app.config.sponsorblock_enabled is True
        assert on_disk(app)["sponsorblock"]["enabled"] is True
        goto(screen, "history")
        await pilot.press("enter")
        assert app.config.history_enabled is False and on_disk(app)["history"] is False


async def test_a_choice_opens_the_picker_and_saves_the_pick(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "preferred_quality")
        await pilot.press("enter")
        await pilot.pause(0.2)
        assert isinstance(app.screen, QualityModal)
        await pilot.press("j", "j", "enter")
        await pilot.pause(0.2)
        assert app.screen is screen and app.config.preferred_quality == "720"
        assert on_disk(app)["preferred_quality"] == "720"


async def test_theme_pick_restyles_the_app_at_once(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "theme")
        await pilot.press("enter")
        await pilot.pause(0.2)
        await pilot.press("j", "j", "enter")
        await pilot.pause(0.2)
        assert app.config.theme == "ocean" and app.has_class("theme-ocean") and not app.has_class("theme-crimson")


async def test_the_browser_picker_lists_detected_browsers_and_the_account_line_follows(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        info = next(r for r in screen._list.query(SettingRow) if r.fld.key == "resolved_browser")
        assert "no cookies" in str(info.query_one(".settings-value").content)
        goto(screen, "browser")
        await pilot.press("enter")
        await pilot.pause(0.2)
        assert isinstance(app.screen, QualityModal)
        await pilot.press("j", "enter")
        await pilot.pause(0.2)
        assert app.config.get("browser") == "firefox"
        assert "firefox" in str(info.query_one(".settings-value").content) and "cookies from this browser" in str(
            info.query_one(".settings-value").content
        )


async def test_a_valid_directory_is_saved_and_the_input_closes(app, tmp_path):
    target = tmp_path / "new" / "videos"
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        row = goto(screen, "video_dir")
        await pilot.press("enter")
        field = row.editor
        assert field.display and field.has_focus
        field.value = str(target)
        await pilot.press("enter")
        assert app.config.video_dir == target and on_disk(app)["video_dir"] == str(target)
        assert not field.display and screen._list.has_focus


@pytest.mark.parametrize(("key", "text", "reason"), [
    ("video_format", "../escape/%(title)s.%(ext)s", "relative path without '..'"),
    ("audio_format", "/abs/%(title)s.%(ext)s", "relative path without '..'"),
    ("video_dir", "relative/dir", "absolute path"),
    ("history_max", "many", "whole number"),
    ("history_max", "10", "from 50 to 5000"),
    ("sponsorblock.categories", "sponsor, bogus", "Unknown: bogus"),
    ("cache_ttl.home", "1", "from 60"),
])
async def test_an_invalid_value_is_refused_with_a_reason_and_nothing_is_saved(app, key, text, reason):
    before = app.config.get(key)
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        row = goto(screen, key)
        await pilot.press("enter")
        field = row.editor
        field.value = text
        await pilot.press("enter")
        assert reason in said(screen)
        assert field.display and app.config.get(key) == before


async def test_a_file_and_an_unwritable_directory_are_refused(app, tmp_path):
    not_a_dir = tmp_path / "plain.txt"
    not_a_dir.write_text("x", encoding="utf-8")
    locked = tmp_path / "locked"
    locked.mkdir()
    posix_modes = sys.platform != "win32"  # Windows ignores directory permission bits
    if posix_modes:
        locked.chmod(0o500)
    try:
        async with app.run_test(size=(110, 50)) as pilot:
            screen = await open_settings(app, pilot)
            row = goto(screen, "audio_dir")
            await pilot.press("enter")
            field = row.editor
            field.value = str(not_a_dir / "sub")
            await pilot.press("enter")
            assert "is a file, not a directory" in said(screen)
            if posix_modes:
                field.value = str(locked / "sub")
                await pilot.press("enter")
                assert "is not writable" in said(screen)
    finally:
        locked.chmod(0o700)


async def test_typing_in_a_field_is_not_taken_by_the_list_keys(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        row = goto(screen, "video_format")
        await pilot.press("enter")
        field = row.editor
        field.value = ""
        await pilot.press("j", "k", "space", "x", "backspace")
        assert field.value == "jk "
        assert screen._list.highlighted_child is row


async def test_escape_cancels_an_edit_before_it_closes_the_page(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        row = goto(screen, "history_max")
        await pilot.press("enter")
        await pilot.press("escape")
        assert app.screen is screen and not row.editor.display
        await pilot.press("escape")
        await pilot.pause(0.1)
        assert app.screen is not screen


async def test_backspace_puts_a_row_back_to_its_default(app):
    app.config.set("history_max", 100)
    app.config.set("sponsorblock.auto_skip", False)
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "history_max")
        await pilot.press("backspace")
        assert app.config.history_max == 500 and on_disk(app)["history_max"] == 500
        goto(screen, "sponsorblock.auto_skip")
        await pilot.press("backspace")
        assert app.config.sponsorblock_auto_skip is True


async def test_cache_ttl_edit_reaches_the_live_cache(app, monkeypatch):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        row = goto(screen, "cache_ttl.metadata")
        await pilot.press("enter")
        row.editor.value = "120"
        await pilot.press("enter")
        app.cache.put_video({"id": "vid00000001", "title": "T"})
        assert app.cache.get_video("vid00000001")
        later = time.time() + 121
        monkeypatch.setattr("src.cache.time.time", lambda: later)
        assert app.cache.get_video("vid00000001") is None


async def test_reload_reads_the_file_and_keeps_unknown_keys(app):
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        text = yaml.dump({"theme": "ocean", "future_key": 7, "cache_ttl": {"home": 99}})
        app.config.path.write_text(text, encoding="utf-8")
        goto(screen, "reload")
        await pilot.press("enter")
        assert app.config.theme == "ocean" and app.has_class("theme-ocean")
        assert app.config.cache_ttl("home") == 99 and app.config.cache_ttl("search") == 1800
        assert "Reloaded" in said(screen)
        goto(screen, "history")
        await pilot.press("enter")
        assert on_disk(app)["future_key"] == 7


async def test_reload_of_a_corrupted_file_reports_and_keeps_memory(app):
    app.config.set("theme", "amber")
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        app.config.path.write_text("theme: [unclosed\n  - : :", encoding="utf-8")
        goto(screen, "reload")
        await pilot.press("enter")
        assert "Reload failed" in said(screen) and "Keeping the settings in memory" in said(screen)
        assert app.config.theme == "amber"
        app.config.path.write_text("- just\n- a list\n", encoding="utf-8")
        await pilot.press("enter")
        assert "mapping" in said(screen) and app.config.theme == "amber"


async def test_a_change_that_cannot_be_written_says_so(app, monkeypatch):
    monkeypatch.setattr(type(app.config), "save", lambda self: False)
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "resume_playback")
        await pilot.press("enter")
        assert app.config.resume_playback_enabled is False
        assert "Could not write the config file" in said(screen)


async def test_clear_history_needs_a_second_enter(app, tmp_path):
    from src import history, search_history

    history.add({"id": "abc12345678", "title": "T", "uploader": "U"})
    search_history.add("python")
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "clear_history")
        await pilot.press("enter")
        assert "again to confirm" in said(screen) and history.all_entries()
        await pilot.press("j", "k", "enter")
        assert history.all_entries()
        await pilot.press("enter")
        assert not history.all_entries() and search_history.all_queries()
        goto(screen, "clear_search_history")
        await pilot.press("enter", "enter")
        assert not search_history.all_queries()


async def test_clear_cache_removes_cached_files_after_confirmation(app, tmp_path):
    feed = tmp_path / "feed_home.json"
    feed.write_text("[]", encoding="utf-8")
    thumb = tmp_path / "thumbs" / "a.jpg"
    thumb.write_bytes(b"x")
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "clear_cache")
        await pilot.press("enter")
        assert feed.exists()
        await pilot.press("enter")
        await app.workers.wait_for_complete()
        await pilot.pause(0.1)
        assert not feed.exists() and not thumb.exists()
        assert "Cache cleared" in said(screen)


async def test_the_terminal_picker_lists_what_is_installed_and_saves_the_pick(app, monkeypatch):
    monkeypatch.setattr("src.tui.settings_fields.detect_installed", lambda: [Terminal("konsole", "Konsole", "konsole")])
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        goto(screen, "terminal")
        await pilot.press("enter")
        await pilot.pause(0.2)
        assert isinstance(app.screen, QualityModal)
        assert [value for _, value in app.screen._choices] == ["auto", "konsole", "custom"]
        await pilot.press("j", "enter")
        await pilot.pause(0.2)
        assert app.config.terminal == "konsole" and on_disk(app)["terminal"] == "konsole"


async def test_a_custom_terminal_path_is_typed_and_checked(app, monkeypatch, tmp_path):
    monkeypatch.setattr("src.tui.settings_fields.detect_installed", lambda: [])
    program = tmp_path / "st.exe"
    program.write_text("", encoding="utf-8")
    program.chmod(0o755)
    async with app.run_test(size=(110, 50)) as pilot:
        screen = await open_settings(app, pilot)
        row = goto(screen, "terminal")
        await pilot.press("enter")
        await pilot.pause(0.2)
        await pilot.press("j", "enter")
        await pilot.pause(0.2)
        field = row.editor
        assert field.display and field.value == ""
        field.value = str(tmp_path / "missing")
        await pilot.press("enter")
        assert "full path" in said(screen) and app.config.terminal == "auto"
        field.value = str(program)
        await pilot.press("enter")
        assert app.config.terminal == str(program) and on_disk(app)["terminal"] == str(program)
