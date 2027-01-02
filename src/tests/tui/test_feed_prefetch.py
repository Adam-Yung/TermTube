"""Home extension: cursor continuation, prefetch as the held rows run out, one in flight, progress, typed errors."""

import threading

import pytest

from src.errors import RateLimited
from src.tests.fakes import silence_detail_workers, silence_empty_feed_modal
from src.tests.tui.waits import settle, until


def _entries(n, prefix):
    return [{"id": f"{prefix}{i:06d}"[:11], "title": f"{prefix}{i}"} for i in range(n)]


class _Cursor:
    """Records each advance; ``gate`` holds a take until released."""

    def __init__(self, rows=40, gate=None, error=None):
        self.calls, self.ids, self.exhausted, self.closed = [], [], False, False
        self._rows, self._gate, self._error, self._n = rows, gate, error, 0

    def take(self, count, skip_ids, **_):
        self.calls.append((count, len(skip_ids)))
        if self._gate:
            self._gate.wait(5)
        if self._error:
            raise self._error
        self._n += 1
        return _entries(self._rows, f"x{self._n}")

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    silence_detail_workers(monkeypatch)
    silence_empty_feed_modal(monkeypatch)


async def _setup(app, pilot, count, cursor):
    await settle(app, pilot)  # a late Home load would replace the seeded rows
    screen = app.screen
    panel = screen._list()
    panel.clear_and_set_loading()
    panel.add_entries(_entries(count, "seed"))
    panel.load_page(1)
    panel.finish_loading()
    screen._current_tab = "home"
    screen._feed_cursor = cursor
    return screen, panel


async def test_a_page_near_the_end_prefetches_once(app):
    gate = threading.Event()
    cursor = _Cursor(gate=gate)
    async with app.run_test(size=(100, 30)) as pilot:
        screen, panel = await _setup(app, pilot, 45, cursor)
        screen.action_page_next()
        await until(pilot, lambda: panel.current_page == 2)  # a slow machine turns the page late
        assert "loading 80 more" in panel._status_note()
        screen.action_page_next()
        screen.action_goto_end()
        await pilot.pause(0.2)
        assert len(cursor.calls) == 1 and cursor.calls[0][0] == 80
        gate.set()
        await pilot.pause(0.4)
        assert panel.loaded_count == 45 + 40
        assert f"{panel.loaded_count} loaded" in panel._status_note()


async def test_an_early_page_does_not_prefetch(app):
    cursor = _Cursor()
    async with app.run_test(size=(100, 30)) as pilot:
        screen, panel = await _setup(app, pilot, 80, cursor)
        screen.action_page_next()
        await pilot.pause(0.2)
        assert panel.current_page == 2 and not cursor.calls


async def test_paging_past_the_end_while_prefetching_shows_the_new_page(app):
    gate = threading.Event()
    cursor = _Cursor(gate=gate)
    async with app.run_test(size=(100, 30)) as pilot:
        screen, panel = await _setup(app, pilot, 30, cursor)
        screen.action_goto_end()
        await pilot.pause(0.2)
        screen.action_page_next()
        await pilot.pause(0.1)
        assert panel.is_loading and len(cursor.calls) == 1
        gate.set()
        await pilot.pause(0.4)
        assert not panel.is_loading and panel.selected_entry["id"] == _entries(1, "x1")[0]["id"]


async def test_no_extension_while_a_filter_is_active(app):
    cursor = _Cursor()
    async with app.run_test(size=(100, 30)) as pilot:
        screen, panel = await _setup(app, pilot, 30, cursor)
        panel._filter = "seed"
        screen._on_page_shown()
        assert not screen._can_extend() and not cursor.calls


async def test_an_extension_error_is_typed_and_visible(app):
    cursor = _Cursor(error=RateLimited("429"))
    async with app.run_test(size=(100, 30)) as pilot:
        screen, panel = await _setup(app, pilot, 30, cursor)
        screen.action_page_next()
        await pilot.pause(0.4)
        assert "⚠" in panel._status_note() and "rate" in panel._status_note().lower()
        assert screen._extending_session is None


async def test_changing_view_closes_the_cursor(app):
    cursor = _Cursor()
    async with app.run_test(size=(100, 30)) as pilot:
        screen, _panel = await _setup(app, pilot, 30, cursor)
        screen._load_view("history")
        assert cursor.closed and screen._feed_cursor is None


async def test_an_exhausted_feed_stops_extending(app):
    cursor = _Cursor()
    cursor.exhausted = True
    async with app.run_test(size=(100, 30)) as pilot:
        screen, _panel = await _setup(app, pilot, 30, cursor)
        assert not screen._can_extend()


class _EarlyRows(_Cursor):
    def take(self, count, skip_ids, **kwargs):
        self.calls.append((count, len(skip_ids)))
        if len(self.calls) > 1:
            return _entries(80, "later")
        entries = _entries(self._rows, "first")
        kwargs["on_first_batch"](entries[:15])
        assert self._gate.wait(10)
        return entries


@pytest.mark.parametrize("count", [15, 80])
async def test_paging_during_first_batch_uses_the_arriving_rows(app, monkeypatch, count):
    gate = threading.Event()
    cursor = _EarlyRows(rows=count, gate=gate)
    monkeypatch.setattr("src.feed_cursor.FeedCursor", lambda *a, **k: cursor)
    async with app.run_test(size=(100, 30)) as pilot:
        try:
            await until(pilot, lambda: app.screen._list().loaded_count == 15)
            screen = app.screen
            panel = screen._list()
            await until(pilot, lambda: panel.selected_entry)
            screen.action_goto_end()
            screen.action_page_next()
            assert screen._extending_session is None
        finally:
            gate.set()
        await settle(app, pilot)
        assert panel.loaded_count == count and len(cursor.calls) == 1
        assert panel.selected_entry["id"] == _entries(count, "first")[min(count - 1, 15)]["id"]
