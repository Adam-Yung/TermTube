"""Video that old graphics cards can decode: VP9 or H.264 over AV1 at the same resolution and frame rate.

Runs yt-dlp's real format selection on made-up formats; nothing is fetched.
"""

from functools import partialmethod

import pytest
import yt_dlp

from src import streams
from src.config import Config
from src.tui.screens.watch_command import build_command


def _video(format_id, vcodec, height, fps=30):
    return {"format_id": format_id, "vcodec": vcodec, "acodec": "none", "height": height, "width": height * 16 // 9,
            "fps": fps, "tbr": 1000, "ext": "mp4", "protocol": "https", "url": f"https://cdn/{format_id}"}


_AUDIO = {"format_id": "251", "vcodec": "none", "acodec": "opus", "abr": 160, "tbr": 160, "ext": "webm",
          "protocol": "https", "url": "https://cdn/251"}


def _extract_info(ydl, formats, url, download=True, **_):
    info = {"id": "x", "title": "x", "extractor": "youtube", "extractor_key": "Youtube", "webpage_url": url,
            "formats": [dict(f) for f in (*formats, _AUDIO)]}
    return ydl.process_ie_result(info, download=False)


@pytest.fixture
def offered(monkeypatch):
    """The formats the fake YouTube offers; ``extract_info`` runs the real selection over them."""
    formats: list[dict] = []
    monkeypatch.setattr(yt_dlp.YoutubeDL, "extract_info", partialmethod(_extract_info, formats))
    return formats


@pytest.fixture
def config(tmp_path):
    return Config(path=str(tmp_path / "config.yaml"))


def _picked(config):
    return streams.resolve_stream_url("vid1", config, format_spec=streams.VIDEO_FORMAT)[0]


@pytest.mark.parametrize(
    "formats, wanted",
    [
        ([_video("248", "vp9", 1080), _video("399", "av01.0.08M.08", 1080)], "248"),
        ([_video("137", "avc1.640028", 1080), _video("399", "av01.0.08M.08", 1080)], "137"),
        ([_video("248", "vp9", 1080), _video("401", "av01.0.12M.08", 2160)], "401"),
        ([_video("248", "vp9", 1080, 30), _video("399", "av01.0.09M.08", 1080, 60)], "399"),
    ],
    ids=["vp9-over-av1", "h264-over-av1", "resolution-first", "frame-rate-first"],
)
def test_av1_is_picked_only_when_nothing_else_matches_the_quality(offered, config, formats, wanted):
    offered.extend(formats)
    assert _picked(config) == f"https://cdn/{wanted}"


def test_prefer_av1_restores_yt_dlps_own_order(offered, config):
    offered.extend([_video("248", "vp9", 1080), _video("399", "av01.0.08M.08", 1080)])
    config.set("prefer_av1", True)
    assert _picked(config) == "https://cdn/399"


@pytest.mark.parametrize("raw, want", [(True, True), ("true", False), (1, False), (False, False)])
def test_only_a_literal_true_prefers_av1(config, raw, want):
    assert config.prefer_av1 is False
    config.set("prefer_av1", raw)
    assert config.prefer_av1 is want


@pytest.mark.parametrize("av1, expected", [(False, True), (True, False)])
def test_mpvs_own_yt_dlp_gets_the_same_order(config, av1, expected):
    config.set("prefer_av1", av1)
    cmd = build_command("mpv", input_conf="c", socket_path="s", title="", urls=None, page_url="https://page",
                        fmt=streams.VIDEO_FORMAT, format_sort=streams.codec_sort(config))
    assert ("--ytdl-raw-options-append=format-sort=res,fps,vcodec:vp9" in cmd) is expected
