"""What the demo stage puts in place of YouTube: each function the app calls to reach it, answered from the catalog.

Each replacement keeps the signature of the function it replaces (extra arguments are accepted and ignored) and is set
on the module the app calls through, so the app's own code runs unchanged around it.
"""

from __future__ import annotations

import wave
from pathlib import Path

import catalog

AUDIO_RATE = 2000  # Hz: silent and played with ao=null, so the rate only sets the file size

_videos: dict[str, dict] = {}
_streams: Path = Path()


def _page_batch(url, config, cache, *, skip_ids=None, count=80, on_first_batch=None, **_ignored):
    skip = skip_ids or set()
    return [v for v in _videos.values() if v["id"] not in skip][:count]


def _search_batch(query, config, cache, *, count=50, on_first_batch=None, **_ignored):
    return catalog.search(query)[:count]


def _subscribed_channels(config, cache):
    return catalog.channels()


def _channel_id(url_or_id: str) -> str:
    return url_or_id.rstrip("/").rsplit("/", 1)[-1]


def _channel_info(channel_url, *_ignored, **_also_ignored):
    return catalog.channel_info(_channel_id(channel_url))


def _channel_page(channel_id, tab="videos", token="", **_ignored):
    from src.innertube import ChannelPage

    if tab != "videos" or token:
        return ChannelPage([])
    return ChannelPage(catalog.channel_videos(channel_id))


def _empty_page(*_ignored, **_also_ignored):
    from src.innertube import ChannelPage

    return ChannelPage([])


def _video_details(video_id, **_ignored):
    video = _videos.get(video_id)
    return {k: v for k, v in video.items() if not k.startswith("_")} if video else None


def _comments(video_id, **_ignored):
    from src.innertube_comments import Comment, Comments

    return Comments("ok", tuple(Comment(*row) for row in catalog.comments(video_id)), video_id)


def _more_comments(video_id, **_ignored):
    """A second and last page: the token of the first is the video's id."""
    return _comments(video_id)._replace(more="")


def _suggestions(query, **_ignored):
    typed = query.lower()
    titles = [v["title"].lower() for v in _videos.values()]
    return [t for t in catalog.SEARCH_HISTORY + titles if t.startswith(typed)][:8]


def write_silence(path: Path, seconds: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(1)
        out.setframerate(AUDIO_RATE)
        out.writeframes(b"\x80" * (AUDIO_RATE * seconds))
    return path


def _audio_for(video_id, *_ignored, **_also_ignored):
    """A silent file as long as the video, made on first play, so the player bar shows the real duration."""
    path = _streams / f"{video_id}.wav"
    if not path.exists():
        video = _videos.get(video_id) or {"duration": 240}
        write_silence(path, int(video["duration"]))
    return [str(path)]


def _segments(video_id, categories=None, *, store=True):
    from src.sponsorblock import Segment

    duration = (_videos.get(video_id) or {}).get("duration") or 0
    return [Segment(start, end, kind) for start, end, kind in catalog.segments(duration)] if duration else []


def _a_browser(config):
    return "firefox"


def _nothing(*_ignored, **_also_ignored):
    return None


def install(videos: list[dict], streams: Path, put=setattr) -> None:
    """Replace the network functions; call after the stage has set the environment and before the app starts.

    ``put`` sets one attribute: tests pass ``monkeypatch.setattr`` so the replacements end with the test.
    """
    global _streams
    from src import cookies, innertube, innertube_comments, sponsorblock, ytdlp
    from src import streams as stream_urls
    from src.tui.screens.mixins import feed_loader, item_actions

    _videos.clear()
    _videos.update((v["id"], v) for v in videos)
    _streams = streams
    replacements = [
        (ytdlp, "fetch_page_batch", _page_batch), (ytdlp, "fetch_search_batch", _search_batch),
        (ytdlp, "fetch_subscribed_channels", _subscribed_channels),
        (innertube, "fetch_channel_info", _channel_info), (innertube, "resolve_channel_id", _channel_id),
        (innertube, "fetch_channel_page", _channel_page), (innertube, "fetch_playlist_page", _empty_page),
        (innertube, "fetch_video_details", _video_details), (innertube_comments, "fetch_comments", _comments),
        (innertube_comments, "fetch_more", _more_comments),
        (innertube, "fetch_suggestions", _suggestions),
        (stream_urls, "request_prefetch", _nothing), (stream_urls, "resolve_for_playback", _audio_for),
        (stream_urls, "re_resolve", _audio_for), (sponsorblock, "fetch_segments", _segments),
        (cookies, "prewarm", _nothing),
        # Home and Subscriptions load only when a browser is set; the fakes above never read its cookies.
        (feed_loader, "resolve_browser", _a_browser),
        # `b` would open the viewer's real browser on a youtube.com link that does not exist.
        (item_actions.webbrowser, "open", _nothing),
    ]
    for module, name, fake in replacements:
        put(module, name, fake)
