"""A stream URL YouTube is not serving yet (yt-dlp's ``available_at``) is held back, not handed to mpv for a 403.

Runs yt-dlp's real format selection on made-up formats; nothing is fetched.
"""

import io
import threading
import time
import urllib.error
import urllib.request
from functools import partial, partialmethod

import pytest
import yt_dlp

from src import player, streams

_HOLD_S = 0.6


def _extract_info(ydl, held, url, download=True, **_):
    formats = [
        {"format_id": "247", "vcodec": "vp9", "acodec": "none", "height": 720, "width": 1280, "fps": 30, "tbr": 900,
         "ext": "webm", "protocol": "https", "url": "https://cdn/video"},
        {"format_id": "251", "vcodec": "none", "acodec": "opus", "abr": 160, "tbr": 160, "ext": "webm",
         "protocol": "https", "url": "https://cdn/audio"},
    ]
    if held:
        formats = [{**f, "available_at": time.time() + held[0]} for f in formats]
    info = {"id": "x", "title": "x", "extractor": "youtube", "extractor_key": "Youtube", "webpage_url": url,
            "formats": formats}
    return ydl.process_ie_result(info, download=False)


class _Server:
    """The media host: answers 403 until ``serves_at``, which may be well before yt-dlp's ``available_at``."""

    def __init__(self):
        self.serves_at = None  # None: not before the hold ends
        self.error = 403
        self.asked = 0

    def urlopen(self, req, timeout=None):
        self.asked += 1
        if self.serves_at is not None and time.time() >= self.serves_at:
            return io.BytesIO(b"x")
        if self.error == 403:
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)
        raise urllib.error.URLError("unreachable")


@pytest.fixture
def server(monkeypatch):
    fake = _Server()
    monkeypatch.setattr(urllib.request, "urlopen", fake.urlopen)
    return fake


@pytest.fixture
def held(monkeypatch, server):
    """Seconds the fake YouTube holds new URLs back; empty the list for a stream playable at once."""
    seconds = [_HOLD_S]
    monkeypatch.setattr(yt_dlp.YoutubeDL, "extract_info", partialmethod(_extract_info, seconds))
    monkeypatch.setattr(streams, "_start_cdn_probe", lambda *a: None)
    streams._stream_cache.clear()
    streams._not_before.clear()
    yield seconds
    streams._stream_cache.clear()
    streams._not_before.clear()


def _timed(fn, *args, **kwargs):
    started = time.monotonic()
    return fn(*args, **kwargs), time.monotonic() - started


@pytest.mark.parametrize("prefetched", [False, True], ids=["fresh", "prefetched-moments-ago"])
def test_playback_waits_until_the_url_is_served(held, prefetched):
    if prefetched:
        streams.prefetch_stream_url("vid1", None)
    told: list[int] = []
    urls, took = _timed(streams.resolve_for_playback, "vid1", None, "ba/b", on_hold=told.append)
    assert urls == ["https://cdn/audio"]
    assert took >= _HOLD_S - 0.15 and told == [1]


def test_a_retry_waits_for_its_new_url_too(held):
    urls, took = _timed(streams.re_resolve, "vid1", None, "ba/b")
    assert urls == ["https://cdn/audio"] and took >= _HOLD_S - 0.15


def test_nothing_waits_for_a_url_that_is_served_already(held):
    held.clear()
    told: list[int] = []
    _, took = _timed(streams.resolve_for_playback, "vid1", None, "ba/b", on_hold=told.append)
    assert took < 0.4 and told == []


def test_no_wait_when_the_server_serves_before_the_hold_ends(held, server):
    held[0] = 30
    server.serves_at = 0
    told: list[int] = []
    urls, took = _timed(streams.resolve_for_playback, "vid1", None, "ba/b", on_hold=told.append)
    assert urls == ["https://cdn/audio"] and took < 0.4 and told == []


def test_the_wait_ends_as_soon_as_the_server_serves(held, server):
    held[0] = 30
    server.serves_at = time.time() + 0.5
    told: list[int] = []
    urls, took = _timed(streams.resolve_for_playback, "vid1", None, "ba/b", on_hold=told.append)
    assert urls == ["https://cdn/audio"] and took < 3 and told == [30]
    server.asked = 0
    streams.resolve_for_playback("vid1", None, "ba/b")
    assert server.asked == 0  # a URL seen served is not asked about again


def test_only_a_refusal_is_waited_out(held, server):
    held[0] = 30
    server.error = None
    _, took = _timed(streams.resolve_for_playback, "vid1", None, "ba/b")
    assert took < 0.4  # mpv reports any other problem itself


def test_stopping_ends_the_wait(held):
    held[0] = 30
    stop = threading.Event()
    threading.Timer(0.3, stop.set).start()
    urls, took = _timed(streams.resolve_for_playback, "vid1", None, "ba/b", cancelled=stop.is_set)
    assert urls is None and took < 3


def test_playback_stopped_while_a_retry_waits_does_not_start_mpv(monkeypatch):
    stopped: list[bool] = []
    spawned: list = []
    monkeypatch.setattr(player, "_spawn", lambda cmd, **_: spawned.append(cmd))
    outcome = player.run_mpv_with_retries(
        partial(_stop_while_building, stopped), headless=True, is_stale=lambda: bool(stopped)
    )
    assert outcome.status == "stale" and spawned == []


def _stop_while_building(stopped, attempt):
    stopped.append(True)
    return ["mpv"]
