"""Incognito: nothing about what is watched or searched is recorded, and nothing of it is saved to the config."""

from __future__ import annotations

import os

import pytest

from src import history, search_history
from src.config import Config
from src.progress import ProgressTracker, start_offset

_ENTRY = {"id": "dQw4w9WgXcQ", "title": "T", "duration": 600}


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "HISTORY_PATH", tmp_path / "history.json")
    monkeypatch.setattr(search_history, "SEARCH_HISTORY_PATH", tmp_path / "search_history.json")
    return Config(path=str(tmp_path / "config.yaml"))


def test_incognito_is_off_at_start_and_never_saved(config):
    assert config.incognito is False
    config.incognito = True
    config.save()
    assert "incognito" not in config.path.read_text(encoding="utf-8")
    assert Config(path=str(config.path)).incognito is False
    assert config.search_history_enabled and config.search_suggestions_enabled


def test_nothing_is_added_while_incognito_and_recording_resumes_after(config):
    config.incognito = True
    history.add(_ENTRY, config)
    search_history.add("secret", config)
    assert history.get(_ENTRY["id"]) is None and "secret" not in search_history.all_queries()
    config.incognito = False
    history.add(_ENTRY, config)
    search_history.add("public", config)
    assert history.get(_ENTRY["id"]) and "public" in search_history.all_queries()


def _saved_at_100(config):
    history.add(_ENTRY, config)
    history.record_progress(_ENTRY["id"], resume_s=100, watched=20)


def _play(tracker, start):
    for pos in range(start, start + 8):
        tracker.tick(float(pos), 600.0)


def test_an_incognito_play_reads_the_resume_point_but_leaves_the_record_alone(config):
    _saved_at_100(config)
    before = history.get(_ENTRY["id"])
    config.incognito = True
    assert start_offset(_ENTRY, config) == 100
    tracker = ProgressTracker(_ENTRY, config)
    _play(tracker, 200)
    config.incognito = False  # leaving incognito mid-play must not record that play
    _play(tracker, 300)
    tracker.finish()
    assert history.get(_ENTRY["id"]) == before


def test_entering_incognito_mid_play_stops_recording(config):
    _saved_at_100(config)
    tracker = ProgressTracker(_ENTRY, config)
    config.incognito = True
    _play(tracker, 200)
    tracker.finish(completed=True)
    assert history.get(_ENTRY["id"])["resume_s"] == 100


def test_the_search_dialog_asks_for_no_suggestions_while_incognito(config):
    from types import SimpleNamespace

    from src.tui.screens.search_modal import SearchModal

    timers = []
    modal = SimpleNamespace(_seq=0, _debounce=None, _remote=["old"], app=SimpleNamespace(config=config),
                            set_timer=lambda *a: timers.append(a))
    config.incognito = True
    SearchModal._schedule_suggestions(modal, "some words")
    assert not timers and modal._remote == []
    config.incognito = False
    SearchModal._schedule_suggestions(modal, "some words")
    assert timers


@pytest.fixture
def disk(tmp_path, monkeypatch):
    for name in ("CACHE_DIR", "VIDEO_DIR"):
        monkeypatch.setattr(f"src.cache.{name}", tmp_path / name)
        (tmp_path / name).mkdir()
    monkeypatch.setattr("src.cache._SUPPRESSED_PATH", tmp_path / "suppressed.json")
    return tmp_path


def _files(root):
    return sorted(p.name for p in root.rglob("*") if p.is_file() and p.suffix != ".yaml")


def test_the_cache_keeps_searches_and_played_videos_off_the_disk_while_incognito(config, disk):
    from src.cache import Cache

    cache = Cache({}, private=lambda: config.incognito)
    config.incognito = True
    cache.put_video(_ENTRY)
    cache.put_feed("search_abc", [_ENTRY["id"]])
    cache.suppress_video(_ENTRY["id"])
    for _ in range(3):
        cache.register_focus(_ENTRY["id"])
    assert _files(disk) == [] and not cache.is_suppressed(_ENTRY["id"])
    assert cache.get_video(_ENTRY["id"])["title"] == "T"  # still cached in memory
    cache.put_feed("home", [_ENTRY["id"]])  # without its entries on disk the list could not be shown anyway
    assert _files(disk) == []


def test_skip_segments_are_not_stored_for_a_video_played_incognito(tmp_path, monkeypatch):
    from src import sponsorblock

    monkeypatch.setattr(sponsorblock, "_CACHE_DIR", tmp_path / "segments")
    monkeypatch.setattr(sponsorblock, "_request", lambda url: b"[]")
    sponsorblock.fetch_segments(_ENTRY["id"], store=False)
    assert not (tmp_path / "segments").exists()
    sponsorblock.fetch_segments(_ENTRY["id"])
    assert (tmp_path / "segments").exists()


def test_new_thumbnails_go_to_a_directory_that_is_removed_on_exit(tmp_path, monkeypatch):
    from src.ui import thumbnail

    monkeypatch.setattr(thumbnail, "THUMB_DIR", tmp_path / "thumbs")
    monkeypatch.setattr(thumbnail, "RENDERED_DIR", tmp_path / "rendered")
    (tmp_path / "thumbs").mkdir()
    (tmp_path / "thumbs" / "old.jpg").write_bytes(b"x")
    thumbnail.set_private(True)
    try:
        assert thumbnail._thumb_path("old") == tmp_path / "thumbs" / "old.jpg"  # what is cached is still used
        new, art = thumbnail._thumb_path("new"), thumbnail._rendered_cache_path("new", 1, 1, "pil")
        assert tmp_path / "thumbs" not in new.parents and art.parent == new.parent
        new.write_bytes(b"x")
    finally:
        thumbnail.set_private(False)
    assert thumbnail._thumb_path("new") == tmp_path / "thumbs" / "new.jpg"
    assert new.exists()  # the image on screen re-reads its file when it redraws
    thumbnail.discard_private()
    assert not new.parent.exists()


def test_nothing_is_logged_while_incognito(tmp_path, monkeypatch):
    from src import logger, player

    monkeypatch.setattr(logger, "_LOG_DIR", tmp_path)
    logger.setup(debug=True)
    try:
        logger.set_private(True)
        logger.info("search %r", "secret")
        assert player.debug_log_path("mpv") is None
        logger.set_private(False)
        logger.info("search %r", "public")
        written = logger.log_file().read_text(encoding="utf-8")
        assert "public" in written and "secret" not in written and player.debug_log_path("mpv")
    finally:
        logger.set_private(False)
        logger.setup(debug=False)


def test_a_search_begun_incognito_writes_nothing_even_after_the_mode_is_left(config, disk):
    from src.cache import Cache
    from src.search_stack import SearchStack

    cache = Cache({}, private=lambda: config.incognito)
    view = cache.private_view()  # what a search submitted while incognito is given
    view.put_video(_ENTRY)
    view.put_feed("search_abc", [_ENTRY["id"]])
    assert _files(disk) == [] and cache.get_video(_ENTRY["id"])
    cache.put_video(_ENTRY)
    assert _files(disk) == [f"{_ENTRY['id']}.json"]
    stack = SearchStack()
    assert stack.push("q", private=True).private
    assert not stack.push("q").private  # searching again out of incognito is an ordinary search


@pytest.mark.parametrize("leave", ["forced_quit", "emergency"])
def test_a_forced_exit_removes_the_incognito_thumbnails(leave, monkeypatch):
    from src import main
    from src.tui.screens import main_screen
    from src.ui import thumbnail

    monkeypatch.setattr(main_screen.os, "_exit", lambda code: None)
    thumbnail.set_private(True)
    made = thumbnail._thumb_path("new")
    made.write_bytes(b"x")
    main_screen._force_exit() if leave == "forced_quit" else main._emergency_cleanup()
    assert not made.parent.exists()
    late = thumbnail._thumb_path("late")  # a worker that finishes during shutdown cannot bring it back
    with pytest.raises(OSError):
        late.parent.mkdir(parents=True, exist_ok=True)
        late.write_bytes(b"x")
    assert not made.parent.exists()


def test_startup_removes_what_a_killed_session_left(monkeypatch):
    from src.ui import thumbnail

    dead, live = thumbnail._PRIVATE_ROOT / "999999999", thumbnail._PRIVATE_ROOT / str(os.getppid())
    for directory in (dead, live):
        directory.mkdir(parents=True)
    thumbnail.sweep_private()
    assert not dead.exists() and live.exists() == (os.name != "nt")
