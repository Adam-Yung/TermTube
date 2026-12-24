"""The demo stage (scripts/demo): a fictional YouTube answered without the network."""

import socket
import urllib.error
import urllib.request
import wave
from pathlib import Path

import pytest

from src.tests.fakes import demo_module

catalog = demo_module("catalog")
fakes = demo_module("fakes")
pixelart = demo_module("pixelart")
stage = demo_module("stage")


@pytest.fixture
def staged(monkeypatch, tmp_path):
    videos = catalog.videos()
    fakes.install(videos, tmp_path, put=monkeypatch.setattr)
    return videos


def test_every_id_is_unique_and_never_a_real_youtube_id():
    ids = [v["id"] for v in catalog.videos()]
    assert len(set(ids)) == len(ids)
    assert all(len(i) == 11 and i.startswith("demo") for i in ids)


def test_search_and_details_come_from_the_catalog(staged):
    from src import innertube, ytdlp

    found = ytdlp.fetch_search_batch("ramen", None, None, count=50)
    assert [v["title"] for v in found] == ["Perfect Ramen in 20 Minutes, One Pot"]
    assert innertube.fetch_video_details(found[0]["id"])["description"].startswith("Perfect Ramen")
    assert innertube.fetch_suggestions("gra") == ["gravity assist"]


def test_a_channel_url_opens_its_fictional_channel(staged):
    from src import innertube

    video = staged[1]
    info = innertube.fetch_channel_info(video["channel_url"])
    page = innertube.fetch_channel_page(info["channel_id"], "videos")
    assert info["channel"] == "Orbit Lab" and {v["uploader"] for v in page.entries} == {"Orbit Lab"}


def test_playback_gets_a_silent_local_file_as_long_as_the_video(staged, tmp_path):
    from src import streams

    shortest = min(staged, key=lambda v: v["duration"])
    (path,) = streams.resolve_for_playback(shortest["id"], None, "bestaudio")
    with wave.open(path) as audio:
        assert audio.getnframes() / audio.getframerate() == shortest["duration"]
    assert Path(path).parent == tmp_path


def test_sponsorblock_segments_fall_inside_the_video(staged):
    from src import sponsorblock

    video = staged[0]
    segments = sponsorblock.fetch_segments(video["id"])
    assert {s.category for s in segments} == {"sponsor", "selfpromo"}
    assert all(0 < s.start < s.end < video["duration"] for s in segments)


def test_the_same_seed_draws_the_same_picture():
    assert pixelart.render("city", "a").tobytes() == pixelart.render("city", "a").tobytes()
    assert pixelart.render("city", "a").tobytes() != pixelart.render("city", "b").tobytes()


def test_stage_guard_refuses_non_local_hosts(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", socket.getaddrinfo)  # restored after the test
    stage.guard_network()
    with pytest.raises(socket.gaierror):
        socket.getaddrinfo("example.com", 443)


def test_stage_writes_only_inside_its_workdir(monkeypatch, tmp_path):
    workdir = tmp_path / "stage"
    with pytest.raises(SystemExit, match="refusing to write outside"):
        stage.check_private(workdir)
    for target, name in (("src.history.HISTORY_PATH", "h.json"), ("src.playlist._PLAYLISTS_PATH", "p.json"),
                         ("src.search_history.SEARCH_HISTORY_PATH", "s.json"), ("src.cache.THUMB_DIR", "thumbs")):
        monkeypatch.setattr(target, workdir / "cfg" / name)
    stage.check_private(workdir)


def test_stage_guard_does_not_use_a_proxy(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", socket.getaddrinfo)  # restored after the test
    monkeypatch.setenv("no_proxy", "")
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9")
    stage.guard_network()
    with pytest.raises(urllib.error.URLError, match="demo stage does not use the network"):
        urllib.request.urlopen("https://example.com", timeout=2)
