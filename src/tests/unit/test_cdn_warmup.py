"""Tests for CDN readiness probing in src/streams.py."""

import threading
import time
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def clear_caches():
    """Reset module-level caches between tests."""
    import src.streams as streams
    streams._stream_cache.clear()
    streams._cdn_ready_events.clear()
    yield
    streams._stream_cache.clear()
    streams._cdn_ready_events.clear()


class TestPutCachedStreamUrl:
    def test_stores_url_with_timestamp(self):
        import src.streams as streams

        with patch.object(streams, '_start_cdn_probe'):
            streams.put_cached_stream_url("vid1", "ba/b", ["https://example.com/stream"])

        result = streams.get_cached_stream_url("vid1", "ba/b")
        assert result == ["https://example.com/stream"]

    def test_triggers_cdn_probe(self):
        import src.streams as streams

        with patch.object(streams, '_start_cdn_probe') as mock_probe:
            streams.put_cached_stream_url("vid1", "ba/b", ["https://cdn.example.com/a"])

        mock_probe.assert_called_once_with("vid1", "ba/b", ["https://cdn.example.com/a"])

    def test_evicts_oldest_when_over_capacity(self):
        import src.streams as streams

        with patch.object(streams, '_start_cdn_probe'):
            for i in range(streams._STREAM_CACHE_MAX + 1):
                streams.put_cached_stream_url(f"vid{i}", "ba/b", [f"https://cdn/{i}"])

        assert len(streams._stream_cache) == streams._STREAM_CACHE_MAX


class TestStartCdnProbe:
    def test_creates_event_and_starts_thread(self):
        import src.streams as streams

        with patch('threading.Thread') as mock_thread:
            mock_thread.return_value = MagicMock()
            streams._start_cdn_probe("vid1", "ba/b", ["https://cdn.example.com/a"])

        key = "vid1:ba/b"
        assert key in streams._cdn_ready_events
        assert isinstance(streams._cdn_ready_events[key], threading.Event)
        mock_thread.assert_called_once()
        mock_thread.return_value.start.assert_called_once()

    def test_evicts_oldest_event_when_over_capacity(self):
        import src.streams as streams

        with patch('threading.Thread') as mock_thread:
            mock_thread.return_value = MagicMock()
            for i in range(streams._EVENTS_MAX + 1):
                streams._start_cdn_probe(f"vid{i}", "ba/b", [f"https://cdn/{i}"])

        assert len(streams._cdn_ready_events) <= streams._EVENTS_MAX


class TestWaitForStreamUrlReady:
    def test_returns_instantly_when_event_already_set(self):
        import src.streams as streams

        key = "vid1:ba/b"
        ev = threading.Event()
        ev.set()
        streams._cdn_ready_events[key] = ev

        t0 = time.time()
        streams.wait_for_stream_url_ready("vid1", "ba/b")
        elapsed = time.time() - t0

        assert elapsed < 0.1

    def test_blocks_until_event_is_set(self):
        import src.streams as streams

        key = "vid1:ba/b"
        ev = threading.Event()
        streams._cdn_ready_events[key] = ev

        timer = threading.Timer(0.3, ev.set)
        timer.daemon = True
        timer.start()

        t0 = time.time()
        streams.wait_for_stream_url_ready("vid1", "ba/b")
        elapsed = time.time() - t0

        assert 0.2 < elapsed < 1.0

    def test_falls_back_to_cache_age_when_no_event(self):
        import src.streams as streams

        # Simulate URL cached 10 seconds ago (well past warmup)
        streams._stream_cache["vid1:ba/b"] = (time.time() - 10, ["https://cdn/x"])

        t0 = time.time()
        streams.wait_for_stream_url_ready("vid1", "ba/b")
        elapsed = time.time() - t0

        assert elapsed < 0.1  # no-op since URL is old enough

    def test_returns_immediately_when_no_cache_entry(self):
        import src.streams as streams

        t0 = time.time()
        streams.wait_for_stream_url_ready("nonexistent", "ba/b")
        elapsed = time.time() - t0

        assert elapsed < 0.1


class TestProbeCdnReady:
    def test_sets_event_on_success(self):
        import src.streams as streams

        key = "vid1:ba/b"
        ev = threading.Event()
        streams._cdn_ready_events[key] = ev

        mock_resp = MagicMock()
        mock_resp.read.return_value = b'\x00'

        with patch('urllib.request.urlopen', return_value=mock_resp):
            streams._probe_cdn_ready("https://cdn.example.com/stream", ev)

        assert ev.is_set()

    def test_retries_on_failure_then_sets_event(self):
        import urllib.error

        import src.streams as streams

        key = "vid1:ba/b"
        ev = threading.Event()
        streams._cdn_ready_events[key] = ev

        mock_resp = MagicMock()
        mock_resp.read.return_value = b'\x00'
        refused = urllib.error.URLError("Connection refused")

        with patch('urllib.request.urlopen', side_effect=[refused, refused, mock_resp]) as urlopen:
            with patch('time.sleep'):  # skip actual sleeps in test
                streams._probe_cdn_ready("https://cdn.example.com/stream", ev)

        assert ev.is_set()
        assert urlopen.call_count == 3


def test_probe_reads_just_one_byte_even_if_range_is_ignored():
    from src import streams

    response = MagicMock()
    with patch("urllib.request.urlopen", return_value=response):
        streams._first_byte("https://example.invalid/stream")
    response.read.assert_called_once_with(1)
    response.close.assert_called_once()


def test_failed_read_closes_the_response():
    from src import streams

    response = MagicMock()
    response.read.side_effect = TimeoutError
    with patch("urllib.request.urlopen", return_value=response), pytest.raises(TimeoutError):
        streams._first_byte("https://example.invalid/stream")
    response.close.assert_called_once()


def test_failed_probe_only_sleeps_between_attempts():
    from src import streams

    with patch.object(streams, "_first_byte", side_effect=OSError) as read, patch("time.sleep") as sleep:
        streams._probe_cdn_ready("https://example.invalid/stream", threading.Event())
    assert read.call_count == 3
    assert sleep.call_count == 2


def test_replaced_probe_cannot_wake_the_new_stream():
    from src import streams

    with patch("threading.Thread") as thread, patch.object(streams, "_first_byte"):
        streams._start_cdn_probe("a", "b", ["old"])
        first = thread.call_args.kwargs
        old = streams._cdn_ready_events["a:b"]
        streams._start_cdn_probe("a", "b", ["new"])
        first["target"](*first["args"])
        assert old.is_set()
        assert not streams._cdn_ready_events["a:b"].is_set()
