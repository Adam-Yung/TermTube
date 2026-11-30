from __future__ import annotations

import math
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable

import yt_dlp

from src import logger
from src.local_files import is_local_id
from src.ytdlp import base_opts, new_cancel_event, release_cancel_event

AUDIO_FORMAT = "ba/b"
VIDEO_FORMAT = "bv+ba/b"

_STREAM_URL_TTL = 3600 * 5  # YouTube CDN URLs expire after about 6 hours
_STREAM_CACHE_MAX = 80  # two entries per video: audio and video
_EVENTS_MAX = 25
_STREAM_URL_WARMUP_MAX = 1.5
_WAIT_SLICE_S = 0.1  # how often a waiting playback notices that it was cancelled
_REFUSAL_RECHECK_S = 1.0
# Older graphics cards decode VP9 and H.264 but not AV1, which then plays on the processor.
_DECODABLE_SORT = ["res", "fps", "vcodec:vp9"]

_stream_cache: dict[str, tuple[float, list[str]]] = {}
_stream_cache_lock = threading.Lock()
_flights: dict[str, threading.Event] = {}  # one per extraction running now, set when it ends
_flights_lock = threading.Lock()
# URL -> the latest time YouTube should start serving it, for URLs not yet seen to be served.
_not_before: dict[str, float] = {}
_not_before_lock = threading.Lock()
_cdn_ready_events: dict[str, threading.Event] = {}
_cdn_ready_lock = threading.Lock()


def _key(video_id: str, format_spec: str) -> str:
    return f"{video_id}:{format_spec}"


def codec_sort(config) -> list[str]:
    """yt-dlp ``format_sort``: resolution and frame rate first, then a codec hardware can decode. Empty to keep AV1."""
    return [] if config is not None and config.prefer_av1 else list(_DECODABLE_SORT)


def resolve_stream_url(
    video_id: str,
    config,
    format_spec: str = AUDIO_FORMAT,
    cancel_event: threading.Event | None = None,
) -> list[str] | None:
    """Resolve a video ID to direct stream URL(s): one for audio, two (video, audio) for merged formats.

    Returns None on failure or cancellation. Never uses cookies (see docs/code/src/ytdlp.py.md).
    """
    if is_local_id(video_id):
        return None
    cancel = cancel_event or new_cancel_event()
    opts = base_opts(skip_manifests=False)
    opts['format'] = format_spec
    opts['format_sort'] = codec_sort(config)

    logger.debug("resolve_stream_url: video_id=%s format=%s", video_id, format_spec)
    try:
        if cancel.is_set():
            return None
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
            if cancel.is_set() or not info:
                return None
            formats = info.get('requested_formats') or ([info] if info.get('url') else [])
            if formats:
                urls = [f['url'] for f in formats]
                _hold(urls, max(f.get('available_at') or 0 for f in formats))
                return urls
    except Exception as exc:
        logger.debug("resolve_stream_url failed: %s", exc)
    finally:
        if cancel_event is None:
            release_cancel_event(cancel)
    return None


def _hold(urls: list[str], ready_at: float) -> None:
    """Remember until when the server may answer 403 to ``urls``."""
    now = time.time()
    with _not_before_lock:
        for url in [u for u, at in _not_before.items() if at <= now]:
            del _not_before[url]
        if ready_at > now:
            _not_before.update(dict.fromkeys(urls, ready_at))


def _seconds_held(urls: list[str]) -> float:
    with _not_before_lock:
        ready_at = max((_not_before.get(url, 0) for url in urls), default=0)
    return max(0.0, ready_at - time.time())


def _first_byte(url: str) -> None:
    """Ask the media host for one byte of ``url``; raises what ``urlopen`` raises."""
    req = urllib.request.Request(url, method="GET")
    req.add_header("Range", "bytes=0-0")
    resp = urllib.request.urlopen(req, timeout=2)
    resp.read()
    resp.close()


def _refused(url: str) -> bool:
    try:
        _first_byte(url)
    except urllib.error.HTTPError as exc:
        return exc.code == 403
    except OSError:
        return False
    return False


def _sleep(seconds: float, cancelled: Callable[[], bool]) -> None:
    deadline = time.monotonic() + seconds
    while (left := deadline - time.monotonic()) > 0 and not cancelled():
        time.sleep(min(left, _WAIT_SLICE_S))


def _wait_until_served(
    urls: list[str], cancelled: Callable[[], bool], on_hold: Callable[[int], None] | None = None
) -> bool:
    """Block while the server refuses held ``urls``, at most until their hold ends. False if cancelled.

    The server often serves a URL before its hold ends, so it is asked instead of slept out.
    """
    while (left := _seconds_held(urls)) > 0 and not cancelled():
        if not any(_refused(url) for url in urls):
            break
        if on_hold:
            on_hold(math.ceil(left))
            on_hold = None
        _sleep(min(left, _REFUSAL_RECHECK_S), cancelled)
    if cancelled():
        return False
    with _not_before_lock:
        for url in urls:
            _not_before.pop(url, None)
    return True


def get_cached_stream_url(video_id: str, format_spec: str) -> list[str] | None:
    """Return pre-resolved stream URLs if cached and fresh, else None."""
    key = _key(video_id, format_spec)
    with _stream_cache_lock:
        entry = _stream_cache.get(key)
        if entry is None:
            return None
        ts, urls = entry
        if time.time() - ts > _STREAM_URL_TTL:
            del _stream_cache[key]
            return None
        return urls


def put_cached_stream_url(video_id: str, format_spec: str, urls: list[str]) -> None:
    """Cache resolved stream URLs and start the CDN readiness probe."""
    with _stream_cache_lock:
        _stream_cache[_key(video_id, format_spec)] = (time.time(), urls)
        if len(_stream_cache) > _STREAM_CACHE_MAX:
            oldest_key = min(_stream_cache, key=lambda k: _stream_cache[k][0])
            del _stream_cache[oldest_key]
    _start_cdn_probe(video_id, format_spec, urls)


def invalidate_cached_stream_url(video_id: str, format_spec: str) -> None:
    with _stream_cache_lock:
        _stream_cache.pop(_key(video_id, format_spec), None)


def _probe_cdn_ready(url: str, key: str) -> None:
    """Range-GET the CDN until it answers (3 tries), then signal readiness either way."""
    for _ in range(3):
        try:
            _first_byte(url)
            break
        except (urllib.error.HTTPError, urllib.error.URLError, OSError):
            time.sleep(0.5)
    with _cdn_ready_lock:
        ev = _cdn_ready_events.get(key)
    if ev:
        ev.set()


def _start_cdn_probe(video_id: str, format_spec: str, urls: list[str]) -> None:
    key = _key(video_id, format_spec)
    ev = threading.Event()
    with _cdn_ready_lock:
        _cdn_ready_events[key] = ev
        if len(_cdn_ready_events) > _EVENTS_MAX:
            del _cdn_ready_events[next(iter(_cdn_ready_events))]
    threading.Thread(target=_probe_cdn_ready, args=(urls[0], key), daemon=True).start()


def wait_for_stream_url_ready(video_id: str, format_spec: str) -> None:
    """Block until the CDN probe finishes or ``_STREAM_URL_WARMUP_MAX`` s pass."""
    key = _key(video_id, format_spec)
    with _cdn_ready_lock:
        ev = _cdn_ready_events.get(key)
    if ev is None:
        # No probe yet (URL resolved inline). The CDN is likely warm from the extraction
        # handshake, so only probe if the URL is younger than the warmup window.
        with _stream_cache_lock:
            entry = _stream_cache.get(key)
            if entry is None:
                return
            resolve_ts, urls = entry
        if time.time() - resolve_ts >= _STREAM_URL_WARMUP_MAX:
            return
        _start_cdn_probe(video_id, format_spec, urls)
        with _cdn_ready_lock:
            ev = _cdn_ready_events.get(key)
        if ev is None:
            return
    ev.wait(timeout=_STREAM_URL_WARMUP_MAX)


def _extraction_spec(format_spec: str) -> str:
    """The default audio and video specs share one extraction: the video one returns both URLs."""
    return VIDEO_FORMAT if format_spec == AUDIO_FORMAT else format_spec


def _store(video_id: str, format_spec: str, urls: list[str]) -> None:
    put_cached_stream_url(video_id, format_spec, urls)
    if format_spec == VIDEO_FORMAT:  # [video, audio], or one muxed URL that serves both
        put_cached_stream_url(video_id, AUDIO_FORMAT, urls[-1:])


def _join_or_resolve(video_id: str, config, wanted: str, cancelled: Callable[[], bool]) -> bool:
    """Get ``wanted`` into the cache, never beside another extraction of it. True if it waited for another thread's."""
    spec = _extraction_spec(wanted)
    key = _key(video_id, spec)
    with _flights_lock:
        if get_cached_stream_url(video_id, wanted):
            return False
        running = _flights.get(key)
        if running is None:
            landed = _flights[key] = threading.Event()
    if running is not None:
        while not running.wait(_WAIT_SLICE_S) and not cancelled():
            pass
        return True
    try:
        urls = resolve_stream_url(video_id, config, format_spec=spec)
        if urls:
            _store(video_id, spec, urls)
    finally:
        with _flights_lock:
            del _flights[key]
        landed.set()
    return False


def prefetch_stream_url(video_id: str, config) -> None:
    """Resolve and cache the audio and video URLs ahead of play; no-op if cached or already being resolved."""
    _join_or_resolve(video_id, config, VIDEO_FORMAT, lambda: False)


class _LatestPrefetch:
    """At most one prefetch resolve at a time, and a newer request replaces the one still waiting.

    A thread cannot be stopped, so one per focused row piled up yt-dlp runs while scrolling, each slowing the rest.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._next: tuple | None = None
        self.busy = False

    def request(self, video_id: str, config) -> None:
        with self._lock:
            self._next = (video_id, config)
            if self.busy:
                return
            self.busy = True
        threading.Thread(target=self._drain, daemon=True, name="stream-prefetch").start()

    def _take(self) -> tuple | None:
        with self._lock:
            item, self._next = self._next, None
            self.busy = item is not None
            return item

    def _drain(self) -> None:
        while item := self._take():
            try:
                prefetch_stream_url(*item)
            except Exception as exc:  # the thread must survive to serve the next row
                logger.debug("stream prefetch %s: %s", item[0], exc)


_prefetcher = _LatestPrefetch()


def request_prefetch(video_id: str, config) -> None:
    """Queue ``prefetch_stream_url`` on the one background prefetch thread; returns at once."""
    _prefetcher.request(video_id, config)


def _urls_for(video_id: str, config, format_spec: str, cancelled, on_resolving) -> tuple[list[str] | None, bool]:
    """URLs from the cache, the resolve already running or a fresh one, and whether they are new."""
    urls = get_cached_stream_url(video_id, format_spec)
    if urls:
        return urls, False
    if cancelled():
        return None, False
    if on_resolving:
        on_resolving()
    waited = _join_or_resolve(video_id, config, format_spec, cancelled)
    if waited and not cancelled():
        _join_or_resolve(video_id, config, format_spec, cancelled)  # a no-op unless the one we waited for failed
    return get_cached_stream_url(video_id, format_spec), True


def resolve_for_playback(
    video_id: str,
    config,
    format_spec: str,
    *,
    cancelled: Callable[[], bool] = lambda: False,
    on_resolving: Callable[[], None] | None = None,
    on_hold: Callable[[int], None] | None = None,
) -> list[str] | None:
    """Stream URLs mpv can open now, or None. Blocks while YouTube refuses them.

    ``on_hold`` gets the longest that wait can be, in whole seconds, only if there is one. A new URL is also held
    until the CDN answers a probe.
    """
    urls, new = _urls_for(video_id, config, format_spec, cancelled, on_resolving)
    if not urls:
        return None
    if not _wait_until_served(urls, cancelled, on_hold):
        return None
    if new:
        wait_for_stream_url_ready(video_id, format_spec)
    return urls


def re_resolve(video_id: str, config, format_spec: str) -> list[str] | None:
    """Drop the cached URL and resolve again, after playback of a cached URL failed."""
    invalidate_cached_stream_url(video_id, format_spec)
    _join_or_resolve(video_id, config, format_spec, lambda: False)
    urls = get_cached_stream_url(video_id, format_spec)
    if urls:
        _wait_until_served(urls, lambda: False)
        wait_for_stream_url_ready(video_id, format_spec)
    return urls
