"""Stale-while-revalidate for Home: show the cache at once, read behind it, announce what is new."""

import json
import time
from unittest.mock import MagicMock

import pytest

from src import cache as cache_mod
from src.strings import text
from src.tests.fakes import silence_detail_workers, silence_empty_feed_modal
from src.tests.tui.waits import until


def _entries(n, prefix):
    return [{"id": f"{prefix}{i:06d}"[:11], "title": f"{prefix}{i}"} for i in range(n)]


class _Cursor:
    def __init__(self, rows):
        self.rows, self.takes, self.ids, self.exhausted, self.closed = rows, 0, [], False, False

    def take(self, count, skip_ids, **_):
        self.takes += 1
        self.ids = [e["id"] for e in self.rows]
        return [dict(e) for e in self.rows]

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    silence_detail_workers(monkeypatch)
    silence_empty_feed_modal(monkeypatch)


def _seed_cache(app, age_s):
    cached = _entries(30, "old")
    for e in cached:
        app.cache.put_video(e)
    app.cache.put_feed("home", [e["id"] for e in cached])
    path = cache_mod.CACHE_DIR / "feed_home.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["_cached_at"] = time.time() - age_s
    path.write_text(json.dumps(data), encoding="utf-8")
    return cached


def _install(monkeypatch, cursor):
    monkeypatch.setattr("src.feed_cursor.FeedCursor", lambda *a, **k: cursor)


async def test_a_stale_cache_shows_at_once_and_announces_new_items(app, monkeypatch):
    _seed_cache(app, 700)
    cursor = _Cursor(_entries(5, "new") + _entries(10, "old"))
    _install(monkeypatch, cursor)
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: "↑ 5 new" in app.screen._list()._status_note())
        panel = app.screen._list()
        assert cursor.takes == 1
        assert "↑ 5 new · r to refresh" in panel._status_note()
        ids = panel.seen_ids
        assert not any(i.startswith("new") for i in ids) and any(i.startswith("old") for i in ids)


async def test_the_cursor_row_does_not_move_when_new_items_arrive(app, monkeypatch):
    _seed_cache(app, 700)
    cursor = _Cursor(_entries(5, "new"))
    _install(monkeypatch, cursor)
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: "new" in app.screen._list()._status_note())
        panel = app.screen._list()
        await until(pilot, lambda: panel.selected_entry)  # the cursor is placed only after the next refresh
        before = panel.selected_entry["id"], panel.current_page, panel.loaded_count
        await pilot.pause(0.3)
        assert (panel.selected_entry["id"], panel.current_page, panel.loaded_count) == before


async def test_a_young_cache_is_not_revalidated(app, monkeypatch):
    _seed_cache(app, 60)
    cursor = _Cursor(_entries(5, "new"))
    _install(monkeypatch, cursor)
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(0.6)
        assert cursor.takes == 0
        assert "new" not in app.screen._list()._status_note()


async def test_a_failed_revalidation_is_silent(app, monkeypatch):
    _seed_cache(app, 700)
    cursor = _Cursor([])

    cursor.take = MagicMock(side_effect=RuntimeError("down"))
    _install(monkeypatch, cursor)
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: cursor.take.called and app.screen._list().loaded_count >= 20)


def test_revalidate_threshold_setting_is_validated(tmp_path):
    from src.config import Config

    cfg = Config(path=str(tmp_path / "c.yaml"))
    assert cfg.cache_ttl("home_revalidate") == 600
    cfg._data["cache_ttl"]["home_revalidate"] = "soon"
    assert cfg.cache_ttl("home_revalidate") == 600
    cfg._data["cache_ttl"]["home_revalidate"] = 30
    assert cfg.cache_ttl("home_revalidate") == 30


async def test_played_videos_are_counted_and_z_toggles_them(app, monkeypatch):
    cached = _seed_cache(app, 60)
    for e in cached[:4]:
        app.cache.suppress_video(e["id"])
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: app.screen._list().loaded_count == 26)
        await until(pilot, lambda: "4 hidden" in app.screen._list()._status_note())
        screen, panel = app.screen, app.screen._list()
        assert "4 hidden" in panel._status_note()
        assert panel.loaded_count == 26 and not panel.seen_ids & {e["id"] for e in cached[:4]}
        screen.action_show_played()
        await until(pilot, lambda: panel.loaded_count == 30)
        await until(pilot, lambda: text("video_list.status_played_shown") in panel._status_note())
        assert panel.loaded_count == 30 and text("video_list.status_played_shown") in panel._status_note()
        assert "hidden" not in panel._status_note()
        screen.action_show_played()
        await until(pilot, lambda: panel.loaded_count == 26 and "4 hidden" in panel._status_note())
        assert panel.loaded_count == 26 and "4 hidden" in panel._status_note()


async def test_z_off_the_home_tab_is_only_a_hint(app):
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(0.4)
        screen = app.screen
        screen._current_tab = "history"
        screen.action_show_played()
        assert screen._show_played is False


async def test_cached_home_updates_the_hidden_count_once_per_batch(app, monkeypatch):
    from src.tui.widgets.video_list import VideoListPanel

    cached = _seed_cache(app, 60)
    app.cache.put_home_stash(cached[:2])
    for row in cached[2:7]:
        app.cache.suppress_video(row["id"])
    counts = []
    monkeypatch.setattr(VideoListPanel, "set_hidden", lambda self, count, **kw: counts.append(count))
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: app.screen._list().loaded_count == 25)
        assert counts == [0, 5]


async def test_cached_playlist_never_resolves_as_a_video(app, monkeypatch):
    cached = _seed_cache(app, 60)
    app.cache.put_home_stash([{"id": "PLplaylist", "title": "Playlist", "_is_playlist": True}])
    queued = []
    monkeypatch.setattr("src.streams.request_prefetch", lambda vid, config: queued.append(vid))
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: app.screen._list().loaded_count == len(cached) + 1)
        assert not queued


@pytest.mark.parametrize("stash", [False, True])
@pytest.mark.parametrize("remaining", [1, 81])
async def test_cached_home_reads_past_a_hidden_batch(app, monkeypatch, stash, remaining):
    from src.tests.tui.waits import settle

    cached = _entries(80 + remaining, "row")
    for entry in cached:
        app.cache.put_video(entry)
    held = _entries(1, "stash") if stash else []
    app.cache.put_feed("home", [e["id"] for e in held + cached])
    hidden = {e["id"] for e in cached[:80]}
    monkeypatch.setattr(app.cache, "is_suppressed", hidden.__contains__)
    if stash:
        app.cache.put_video(held[0])
        app.cache.put_home_stash(held)
    cursor = _Cursor([])
    _install(monkeypatch, cursor)
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        panel = app.screen._list()
        assert panel.visible_ids() == [e["id"] for e in held + cached[80:160]]
        assert "80 hidden" in panel._status_note()
        assert not cursor.takes


@pytest.mark.parametrize("stash", [False, True])
async def test_home_reads_the_cached_index_once(app, monkeypatch, stash):
    cached = _seed_cache(app, 60)
    if stash:
        app.cache.put_home_stash(cached[:2])
    read = MagicMock(wraps=cache_mod._read_mapping)
    monkeypatch.setattr(cache_mod, "_read_mapping", read)
    async with app.run_test(size=(100, 30)) as pilot:
        await until(pilot, lambda: app.screen._list().loaded_count == len(cached))
        index = cache_mod.CACHE_DIR / "feed_home.json"
        assert sum(call.args[0] == index for call in read.call_args_list) == 1


async def test_all_hidden_stale_home_reads_the_cursor_and_replaces_the_index(app, monkeypatch):
    from src.tests.tui.waits import settle

    hidden = {row["id"] for row in _seed_cache(app, 700)}
    monkeypatch.setattr(app.cache, "is_suppressed", hidden.__contains__)
    cursor = _Cursor(_entries(15, "new"))
    _install(monkeypatch, cursor)
    read = MagicMock(wraps=app.cache.feed_snapshot)
    monkeypatch.setattr(app.cache, "feed_snapshot", read)
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        assert cursor.takes == 1
        assert app.screen._list().visible_ids() == cursor.ids
        read.assert_called_once_with("home")
        assert app.cache.get_feed("home") == cursor.ids
