"""Changing the look in Settings swaps the panels of a screen in place; the rows, marks and cursor stay."""

import pytest

from src.tests.tui.waits import settle, until
from src.tui import looks
from src.tui.screens.queue_screen import QueueScreen
from src.tui.screens.settings_screen import SettingsScreen
from src.tui.widgets.detail_panel import DetailPanel
from src.tui.widgets.video_list import VideoListPanel


class OtherList(VideoListPanel):
    """A second look that shows the same things."""

    DEFAULT_CSS = "OtherList { width: 1fr; }"


class OtherDetail(DetailPanel):
    pass


@pytest.fixture
def modern(monkeypatch):
    monkeypatch.setitem(looks.PANELS, looks.MODERN, (OtherList, OtherDetail))


async def _change_look(app, pilot, look: str, *, key: str = "look", value: object = None) -> None:
    screen = app.screen
    await pilot.press("comma")
    await until(pilot, lambda: isinstance(app.screen, SettingsScreen))
    app.config.set(key, look if value is None else value)
    await pilot.press("escape")
    await until(pilot, lambda: app.screen is screen and screen._look == look)
    await settle(app, pilot)


def _shown(panel: VideoListPanel) -> list[str]:
    return [e["id"] for e in panel.shown_entries]


@pytest.mark.asyncio
async def test_the_same_rows_marks_and_video_after_a_change(app, modern):
    async with app.run_test(size=(120, 40)) as pilot:
        screen = app.screen
        await until(pilot, lambda: screen._list().loaded_count == 10 and screen._list().selected_entry)
        await until(pilot, lambda: not screen._list_is_filling())
        await pilot.press("j", "m", "j")
        chosen, shown = screen._list().selected_entry["id"], _shown(screen._list())

        await _change_look(app, pilot, "modern")
        panel = screen._list()
        assert isinstance(panel, OtherList) and isinstance(screen._detail(), OtherDetail)
        assert screen.has_class("-look-modern") and not screen.has_class("-look-classic")
        assert panel.selected_entry["id"] == chosen
        assert _shown(panel) == shown
        assert len(panel.marked_entries()) == 1
        await until(pilot, lambda: screen._detail().current_id == chosen)

        await pilot.press("k")
        await pilot.pause()
        assert panel.selected_entry["id"] == shown[shown.index(chosen) - 1], "the keys act on the new panel"
        await _change_look(app, pilot, "classic")
        assert type(screen._list()) is VideoListPanel


@pytest.mark.asyncio
async def test_a_filter_goes_along(app, modern):
    async with app.run_test(size=(120, 40)) as pilot:
        screen = app.screen
        await until(pilot, lambda: screen._list().loaded_count == 10 and not screen._list_is_filling())
        await pilot.press("f", *"video 7", "enter")
        await pilot.pause()
        shown = _shown(screen._list())
        await _change_look(app, pilot, "modern")
        assert screen._list().filter_active and _shown(screen._list()) == shown
        await pilot.press("escape")
        await pilot.pause()
        assert len(screen._list().visible_ids()) == 10


@pytest.mark.asyncio
async def test_a_list_still_loading_is_loaded_again(app, modern, mock_all_externals):
    async with app.run_test(size=(120, 40)) as pilot:
        screen = app.screen
        await until(pilot, lambda: screen._list().loaded_count == 10 and not screen._list_is_filling())
        entries = mock_all_externals["entries"]  # the fetch before used up the fake's one answer
        mock_all_externals["ydl"].extract_info.return_value = {"entries": iter(entries)}
        app.cache.clear_feed("home")
        screen._list().clear_and_set_loading()
        await _change_look(app, pilot, "modern")
        await until(pilot, lambda: isinstance(screen._list(), OtherList) and screen._list().loaded_count == 10)


@pytest.mark.asyncio
async def test_a_page_with_only_a_message_keeps_it(app, monkeypatch):
    monkeypatch.setitem(looks.PANELS, looks.PAGELESS, (OtherList, OtherDetail))
    async with app.run_test(size=(120, 40)) as pilot:
        await until(pilot, lambda: app.screen._list().loaded_count == 10)
        await app.push_screen(QueueScreen())
        await until(pilot, lambda: app.screen._list()._message.display)
        message = str(app.screen._list()._message.content)
        await _change_look(app, pilot, "pageless", key="pageless", value=True)
        assert isinstance(app.screen._list(), OtherList)
        assert str(app.screen._list()._message.content) == message


@pytest.mark.asyncio
async def test_the_queue_page_stays_a_list(app):
    app.config.set("look", "modern")
    async with app.run_test(size=(120, 40)) as pilot:
        await until(pilot, lambda: app.screen._list().loaded_count == 10)
        assert app.screen._look == looks.MODERN
        await app.push_screen(QueueScreen())
        await settle(app, pilot)
        assert app.screen._look == looks.CLASSIC and type(app.screen._list()) is VideoListPanel


def test_a_look_that_is_not_built_reads_as_classic(app, monkeypatch):
    app.config.set("look", "modern")
    monkeypatch.setattr(looks, "PANELS", {looks.CLASSIC: looks.PANELS[looks.CLASSIC]})
    assert looks.current(app.config) == looks.CLASSIC


def test_pageless_belongs_to_classic(app, monkeypatch):
    monkeypatch.setattr(looks, "PANELS", dict.fromkeys((looks.CLASSIC, looks.PAGELESS, looks.MODERN)))
    app.config.set("pageless", True)
    assert looks.current(app.config) == looks.PAGELESS
    app.config.set("look", "modern")
    assert looks.current(app.config) == looks.MODERN
