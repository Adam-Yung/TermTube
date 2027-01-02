"""Pressing play: mpv starts without waiting for SponsorBlock, and resolving the stream raises no toast."""

import asyncio
import time
from functools import partial
from types import SimpleNamespace
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from src import player, streams
from src.tests.tui.waits import until
from src.tui.screens.watch_modal import WatchModal

ENTRY = {"id": "AAAAAAAAAAA", "title": "t", "duration": 60}


class _SlowSponsorBlock:
    """The fetch thread of a SponsorBlock that has not answered: joining it is a wait."""

    def __init__(self):
        self.joins = []

    def join(self, timeout=None):
        self.joins.append(timeout)


def _run_mpv(seen, *args, **kwargs):
    seen["launches"] += 1
    return player.MpvOutcome("stale")


def _resolved(video_id, config, wanted, cancelled):
    streams._stream_cache[f"{video_id}:{wanted}"] = (time.time(), ["https://cdn/x"])
    return False


@pytest.fixture
def launch(app, monkeypatch, temp_history):
    """Record mpv launches, toasts and waits for SponsorBlock."""
    sponsorblock, seen = _SlowSponsorBlock(), {"toasts": [], "launches": 0}
    seen["waits"] = sponsorblock.joins

    monkeypatch.setattr("src.tui.audio_controller.fetch_segments_async", lambda *a, **k: sponsorblock)
    monkeypatch.setattr("src.tui.screens.watch_modal.fetch_segments_async", lambda *a, **k: sponsorblock)
    monkeypatch.setattr(player, "run_mpv_with_retries", partial(_run_mpv, seen))
    monkeypatch.setattr(player, "mpv_exe", lambda: "mpv")
    monkeypatch.setattr(streams, "_join_or_resolve", _resolved)
    monkeypatch.setattr(streams, "wait_for_stream_url_ready", lambda *a: None)
    monkeypatch.setattr(app, "notify", lambda message, **_: seen["toasts"].append(message))
    streams._stream_cache.clear()
    yield seen
    streams._stream_cache.clear()


async def test_audio(app, launch):
    async with app.run_test(size=(100, 30)):
        app.config._data["sponsorblock"] = {"enabled": True}
        app.audio._session = 1
        await asyncio.to_thread(app.audio._launch_worker, ENTRY, 1, "")
    assert launch["launches"] == 1 and launch["waits"] == []
    assert launch["toasts"] == []


async def test_video(app, launch):
    async with app.run_test(size=(100, 30)) as pilot:
        app.config._data["sponsorblock"] = {"enabled": True}
        app.push_screen(WatchModal(ENTRY))
        await until(pilot, lambda: launch["launches"])
    assert launch["launches"] == 1 and launch["waits"] == []
    assert launch["toasts"] == []


async def test_completed_launch_drops_its_temp_file_from_shutdown_cleanup(app, launch):
    before = player._temp_input_confs.copy()
    async with app.run_test(size=(100, 30)):
        app.audio._session = 1
        await asyncio.to_thread(app.audio._launch_worker, ENTRY, 1, "")
    assert player._temp_input_confs == before


async def test_video_launch_exception_releases_input_conf_and_socket(app, launch, monkeypatch):
    monkeypatch.setattr(WatchModal, "on_mount", lambda self: None)
    monkeypatch.setattr(player, "run_mpv_with_retries", MagicMock(side_effect=RuntimeError("spawn failed")))
    close = MagicMock()
    monkeypatch.setattr(player, "close_persistent_socket", close)
    before = player._temp_input_confs.copy()
    async with app.run_test(size=(100, 30)):
        modal = WatchModal(ENTRY)
        await app.push_screen(modal)
        try:
            with pytest.raises(RuntimeError, match="spawn failed"):
                await asyncio.to_thread(WatchModal._launch_video.__wrapped__, modal)
            assert player._temp_input_confs == before
            close.assert_called_once_with(modal._socket)
        finally:
            for path in player._temp_input_confs - before:
                player.remove_input_conf(path)


def test_a_poll_answering_after_stop_cannot_tick_seek_or_redraw():
    video = WatchModal(ENTRY)
    video._tracker = MagicMock()
    video._skip_sponsor_segment = MagicMock(return_value=False)
    video._report_software_decoding = MagicMock()
    video.dismiss = MagicMock()
    app = SimpleNamespace(call_from_thread=MagicMock())
    with patch.object(WatchModal, "app", new_callable=PropertyMock, return_value=app), patch(
        "src.player.poll_audio_properties", lambda **kw: _stop_during_poll(video)
    ):
        WatchModal._poll_mpv_threaded.__wrapped__(video)
    video._tracker.tick.assert_not_called()
    video._skip_sponsor_segment.assert_not_called()
    app.call_from_thread.assert_not_called()


def _stop_during_poll(video):
    video.action_stop()
    return 25.0, 100.0, False


def test_a_redraw_waiting_on_the_ui_thread_is_discarded_after_stop():
    video = WatchModal(ENTRY)
    video.dismiss = MagicMock()
    video.query_one = MagicMock()
    video.action_stop()
    video._show_position(25, 100, False)
    video._show_buffering("waiting")
    video.query_one.assert_not_called()
