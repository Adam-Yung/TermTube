"""A thumbnail worker finishing after its panel is gone must not raise (CI saw WorkerFailed from it)."""

import inspect
from pathlib import Path
from unittest.mock import MagicMock

from textual._context import NoActiveAppError

from src.tests.tui.waits import settle
from src.tui.screens.mixins.detail_focus import DetailFocusMixin


async def test_thumbnail_setters_are_no_ops_after_the_widget_is_removed(app):
    async with app.run_test(size=(100, 30)) as pilot:
        panel = app.screen.query_one("#detail-panel")
        await panel.query_one("#thumbnail").remove()
        await pilot.pause(0.1)
        panel.set_thumbnail_video_id("AAAAAAAAAAA")
        panel.set_thumbnail_loading()
        panel.set_thumbnail_placeholder()
        panel.set_thumbnail_image("AAAAAAAAAAA", Path("nowhere.jpg"))
        panel.set_thumbnail_ansi("AAAAAAAAAAA", "x")


async def test_the_setters_still_reach_the_widget_while_it_exists(app):
    async with app.run_test(size=(100, 30)) as pilot:
        panel = app.screen.query_one("#detail-panel")
        panel.set_thumbnail_video_id("AAAAAAAAAAA")
        await pilot.pause(0.1)
        assert panel._thumbnail() is not None


async def test_a_panel_cleared_right_after_a_resize_asks_for_no_picture(app):
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        panel = app.screen._detail()
        panel.update_basic({"id": "AAAAAAAAAAA", "title": "A"})
        panel.on_resize(None)
        panel.clear()
        await pilot.pause(0.35)  # Let the screen debounce fire after the panel was cleared.
        assert panel.last_entry is None and app.is_running


class _GoneScreen:
    """A popped screen: asking it for its app raises."""

    @property
    def app(self):
        raise NoActiveAppError


def test_the_thumbnail_worker_is_a_no_op_when_its_screen_is_gone():
    body = inspect.unwrap(DetailFocusMixin._thumb_worker)
    assert body(_GoneScreen(), "AAAAAAAAAAA", {"id": "AAAAAAAAAAA"}, 0, MagicMock(), (38, 20)) is None


async def test_resize_reaches_the_screen_debounce_without_a_second_timer(app, monkeypatch):
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        panel = app.screen._detail()
        panel.update_basic({"id": "AAAAAAAAAAA", "title": "A"})
        ask = MagicMock()
        monkeypatch.setattr(panel, "_ask_rerender", ask)
        panel.on_resize(None)
        ask.assert_called_once()
