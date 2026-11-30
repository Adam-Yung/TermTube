"""One yt-dlp resolve per video: playback joins a running prefetch, and prefetches queue instead of piling up."""

import threading
import time

import pytest

from src import streams

VIDEO_URLS = ["https://cdn/video", "https://cdn/audio"]


class FakeResolve:
    """Stands in for yt-dlp: each call blocks until released and records what it was asked for."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.release = threading.Event()
        self.started = threading.Semaphore(0)
        self.running = 0
        self.most_at_once = 0
        self.results: list = []
        self._lock = threading.Lock()

    def __call__(self, video_id, config, format_spec="ba/b", cancel_event=None):
        with self._lock:
            self.calls.append((video_id, format_spec))
            self.running += 1
            self.most_at_once = max(self.most_at_once, self.running)
        self.started.release()
        assert self.release.wait(10), "the test never released the resolve"
        with self._lock:
            self.running -= 1
        return self.results.pop(0) if self.results else list(VIDEO_URLS)


@pytest.fixture
def resolve(monkeypatch):
    fake = FakeResolve()
    monkeypatch.setattr(streams, "resolve_stream_url", fake)
    monkeypatch.setattr(streams, "_start_cdn_probe", lambda *a: None)
    streams._stream_cache.clear()
    streams._cdn_ready_events.clear()
    yield fake
    fake.release.set()
    _wait_for(lambda: not streams._flights and not streams._prefetcher.busy)
    streams._stream_cache.clear()


def _wait_for(done, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not done():
        assert time.monotonic() < deadline, "condition never became true"
        time.sleep(0.01)


def _in_thread(fn, *args, **kwargs):
    result: list = []
    thread = threading.Thread(target=lambda: result.append(fn(*args, **kwargs)), daemon=True)
    thread.start()
    return thread, result


def test_playback_joins_a_slow_prefetch_instead_of_resolving_again(resolve):
    streams.request_prefetch("vid1", None)
    assert resolve.started.acquire(timeout=5)

    play, result = _in_thread(streams.resolve_for_playback, "vid1", None, "ba/b")
    play.join(2.3)  # longer than the old 2 s cap, after which a second resolve started
    assert play.is_alive() and len(resolve.calls) == 1

    resolve.release.set()
    play.join(5)
    assert result == [["https://cdn/audio"]]
    assert len(resolve.calls) == 1


def test_a_prefetch_arriving_during_playback_does_not_resolve_again(resolve):
    play, result = _in_thread(streams.resolve_for_playback, "vid1", None, "ba/b")
    assert resolve.started.acquire(timeout=5)
    streams.request_prefetch("vid1", None)
    time.sleep(0.1)

    resolve.release.set()
    play.join(5)
    _wait_for(lambda: not streams._prefetcher.busy)
    assert result == [["https://cdn/audio"]]
    assert len(resolve.calls) == 1


def test_one_resolve_serves_both_audio_and_video(resolve):
    resolve.release.set()
    streams.prefetch_stream_url("vid1", None)

    assert streams.resolve_for_playback("vid1", None, "ba/b") == ["https://cdn/audio"]
    assert streams.resolve_for_playback("vid1", None, "bv+ba/b") == VIDEO_URLS
    assert resolve.calls == [("vid1", "bv+ba/b")]


def test_a_muxed_stream_fills_both(resolve):
    resolve.release.set()
    resolve.results = [["https://cdn/muxed"]]
    streams.prefetch_stream_url("vid1", None)

    assert streams.get_cached_stream_url("vid1", "ba/b") == ["https://cdn/muxed"]
    assert streams.get_cached_stream_url("vid1", "bv+ba/b") == ["https://cdn/muxed"]


def test_a_chosen_quality_resolves_only_itself(resolve):
    resolve.release.set()
    streams.resolve_for_playback("vid1", None, "bestvideo[height<=720]+bestaudio/best")

    assert resolve.calls == [("vid1", "bestvideo[height<=720]+bestaudio/best")]
    assert streams.get_cached_stream_url("vid1", "ba/b") is None


def test_rapid_prefetches_run_one_at_a_time_and_keep_only_the_latest(resolve):
    streams.request_prefetch("vid0", None)
    assert resolve.started.acquire(timeout=5)
    for i in range(1, 5):
        streams.request_prefetch(f"vid{i}", None)
    time.sleep(0.1)
    assert [vid for vid, _ in resolve.calls] == ["vid0"]

    resolve.release.set()
    _wait_for(lambda: not streams._prefetcher.busy)
    assert [vid for vid, _ in resolve.calls] == ["vid0", "vid4"]
    assert resolve.most_at_once == 1


def test_playback_tries_itself_when_the_prefetch_it_joined_fails(resolve):
    resolve.results = [None]
    streams.request_prefetch("vid1", None)
    assert resolve.started.acquire(timeout=5)
    play, result = _in_thread(streams.resolve_for_playback, "vid1", None, "ba/b")
    time.sleep(0.1)

    resolve.release.set()
    play.join(5)
    assert result == [["https://cdn/audio"]]
    assert len(resolve.calls) == 2


def test_a_cancelled_playback_stops_waiting(resolve):
    streams.request_prefetch("vid1", None)
    assert resolve.started.acquire(timeout=5)
    stop = threading.Event()
    play, result = _in_thread(streams.resolve_for_playback, "vid1", None, "ba/b", cancelled=stop.is_set)
    time.sleep(0.1)
    stop.set()
    play.join(2)
    assert not play.is_alive() and result == [None]


def test_re_resolve_replaces_a_cached_url(resolve):
    resolve.release.set()
    streams.prefetch_stream_url("vid1", None)
    resolve.results = [["https://cdn/video2", "https://cdn/audio2"]]

    assert streams.re_resolve("vid1", None, "ba/b") == ["https://cdn/audio2"]
    assert len(resolve.calls) == 2
