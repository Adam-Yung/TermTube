"""SponsorBlock segment client with a 24 h disk cache."""

from __future__ import annotations

import hashlib
import json
import ssl
import threading
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from src import logger
from src.local_files import is_local_id
from src.plat import get_cache_dir, prune_dir

_UA_VERSION = (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()

_API_BASE = "https://sponsor.ajay.app/api/skipSegments"
_CACHE_DIR = get_cache_dir() / "sb"
_CACHE_TTL = 86400
_REQUEST_TIMEOUT = 3.0
_HASH_PREFIX_LEN = 4
_SSL_PREF_PATH = get_cache_dir() / "ssl_pref"


_ssl_context: ssl.SSLContext | None = None


def _build_ssl_context(pref: str) -> ssl.SSLContext:
    if pref == "certifi":
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


def _read_ssl_pref() -> str | None:
    try:
        if _SSL_PREF_PATH.exists():
            pref = _SSL_PREF_PATH.read_text(encoding="utf-8").strip()
            if pref in ("certifi", "system"):
                return pref
    except OSError:
        pass
    return None


def _write_ssl_pref(pref: str) -> None:
    try:
        _SSL_PREF_PATH.parent.mkdir(parents=True, exist_ok=True)
        _SSL_PREF_PATH.write_text(pref, encoding="utf-8")
    except OSError:
        pass


def _invalidate_ssl_pref() -> None:
    """Forget the SSL preference (memory and disk) so the next request re-probes."""
    global _ssl_context
    _ssl_context = None
    try:
        _SSL_PREF_PATH.unlink(missing_ok=True)
    except OSError:
        pass


def _get_ssl_context() -> ssl.SSLContext | None:
    """Verifying SSL context from the disk-cached preference, else the first of certifi, system that builds.

    Returns None when neither builds: there is no unverified fallback. Probing makes no network call.
    """
    pref = _read_ssl_pref()
    if pref:
        try:
            return _build_ssl_context(pref)
        except Exception:
            pass  # e.g. certifi uninstalled since the preference was written

    for candidate in ("certifi", "system"):
        try:
            ctx = _build_ssl_context(candidate)
        except Exception:
            continue
        _write_ssl_pref(candidate)
        return ctx
    return None


def _cached_ssl_context() -> ssl.SSLContext:
    global _ssl_context
    if _ssl_context is None:
        _ssl_context = _get_ssl_context()
    if _ssl_context is None:
        raise OSError("no verifying TLS context available")
    return _ssl_context


@dataclass(frozen=True, slots=True)
class Segment:
    start: float
    end: float
    category: str


def _cache_path(video_id: str) -> Path:
    return _CACHE_DIR / f"{video_id}.json"


def prune_cache(max_count: int = 300) -> None:
    """Delete segment files past their TTL (they are only dropped when read again) and cap the rest."""
    expired, capped = prune_dir(_CACHE_DIR, "*.json", _CACHE_TTL / 86400, max_count)
    logger.debug("sponsorblock.prune_cache: %d expired, %d capped", expired, capped)


def _read_cache(video_id: str) -> list[Segment] | None:
    path = _cache_path(video_id)
    if not path.exists():
        return None
    try:
        mtime = path.stat().st_mtime
        if time.time() - mtime > _CACHE_TTL:
            path.unlink(missing_ok=True)
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [Segment(start=s["start"], end=s["end"], category=s["category"]) for s in raw]
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return None


def _write_cache(video_id: str, segments: list[Segment]) -> None:
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        data = [{"start": s.start, "end": s.end, "category": s.category} for s in segments]
        _cache_path(video_id).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def _do_fetch(url: str, ctx: ssl.SSLContext) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"TermTube/{_UA_VERSION}"})
    with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT, context=ctx) as resp:
        return resp.read()


def _request(url: str) -> bytes:
    """GET ``url``; one retry with a re-probed SSL context if the cached preference fails."""
    try:
        return _do_fetch(url, _cached_ssl_context())
    except ssl.SSLError:
        logger.debug("SponsorBlock: SSL error with cached pref, re-probing")
        _invalidate_ssl_pref()
        return _do_fetch(url, _cached_ssl_context())


def _hash_prefix(video_id: str) -> str:
    """First four hex chars of sha256(video id): the server learns a bucket, not which video is played."""
    return hashlib.sha256(video_id.encode()).hexdigest()[:_HASH_PREFIX_LEN]


def _parse_segment(item: object) -> Segment | None:
    seg = item.get("segment") if isinstance(item, dict) else None
    if not (isinstance(seg, list) and len(seg) == 2):
        return None
    category = item.get("category", "sponsor")
    try:
        return Segment(start=float(seg[0]), end=float(seg[1]), category=category)
    except (TypeError, ValueError):
        return None


def _parse_segments(data: object, video_id: str) -> list[Segment]:
    """Segments of ``video_id`` from a hash-prefix response, which lists every video in the bucket."""
    if not isinstance(data, list):
        return []
    items = (
        item
        for video in data
        if isinstance(video, dict) and video.get("videoID") == video_id
        for item in video.get("segments") or []
    )
    return [segment for segment in map(_parse_segment, items) if segment]


def fetch_segments(video_id: str, categories: list[str] | None = None, *, store: bool = True) -> list[Segment]:
    """Segments for a video, sorted by start; empty on any failure. Safe in a worker thread.

    Failures are cached as empty for the TTL so a bad video is not re-requested. ``store=False`` leaves no file
    named after the video (incognito).
    """
    if not video_id or is_local_id(video_id):
        return []

    cached = _read_cache(video_id)
    if cached is not None:
        return cached

    remember = _write_cache if store else (lambda *_: None)
    cats_param = json.dumps(categories or ["sponsor", "selfpromo"], separators=(",", ":"))
    query = urllib.parse.urlencode({"categories": cats_param})
    url = f"{_API_BASE}/{_hash_prefix(video_id)}?{query}"
    logger.debug("SponsorBlock fetch: %s", url)

    try:
        raw = _request(url)
    except OSError as exc:
        logger.debug("SponsorBlock fetch failed for %s: %s", video_id, exc)
        remember(video_id, [])
        return []

    try:
        data = json.loads(raw.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        remember(video_id, [])
        return []

    segments = _parse_segments(data, video_id)
    segments.sort(key=lambda s: s.start)
    remember(video_id, segments)
    return segments


def _fetch_and_report(
    video_id: str, categories: list[str], on_done: Callable[[list[Segment]], None], store: bool
) -> None:
    on_done(fetch_segments(video_id, categories, store=store))


def fetch_segments_async(
    video_id: str,
    categories: list[str],
    on_done: Callable[[list[Segment]], None],
    *,
    store: bool = True,
) -> threading.Thread:
    """Fetch segments on a daemon thread and pass them, sorted by start, to ``on_done``."""
    thread = threading.Thread(
        target=_fetch_and_report, args=(video_id, categories, on_done, store), daemon=True, name="sponsorblock"
    )
    thread.start()
    return thread
