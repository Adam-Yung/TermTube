"""Incognito: nothing about what is watched or searched is recorded, and nothing of it is saved to the config."""

from __future__ import annotations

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
