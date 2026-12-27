"""Every way out to the network refuses a local file id. A new outbound call that takes a video id goes in this list."""

import pytest

from src import innertube, innertube_comments, sponsorblock, streams
from src.tui.urls import playback_target, watch_url
from src.ui import thumbnail

LOCAL = "local-0123456789abcdef0123"
URL = "https://i.ytimg.com/vi/x/hqdefault.jpg"


def _refuse(*_args, **_kwargs):
    pytest.fail("a local file id reached the network layer")


@pytest.fixture
def no_requests(monkeypatch):
    monkeypatch.setattr("socket.getaddrinfo", _refuse)
    monkeypatch.setattr("src.ytdlp.base_opts", _refuse)
    monkeypatch.setattr("src.thumbnail_http.download_thumbnail", _refuse)


@pytest.mark.parametrize("call,answer", [
    (lambda: streams.resolve_stream_url(LOCAL, None, "ba/b"), None),
    (lambda: innertube.fetch_video_details(LOCAL), None),
    (lambda: innertube_comments.fetch_comments(LOCAL).state, "error"),
    (lambda: sponsorblock.fetch_segments(LOCAL), []),
    (lambda: thumbnail.download(LOCAL, URL), None),
    (lambda: playback_target({"id": LOCAL}), None),
    (lambda: playback_target({"id": LOCAL, "_local_path": "/v/a.mp4"}), "/v/a.mp4"),
], ids=["streams", "details", "comments", "sponsorblock", "thumbnail", "no-path", "path"])
def test_a_local_id_stays_on_this_machine(no_requests, call, answer):
    assert call() == answer


def test_no_youtube_url_can_be_built_from_a_local_id():
    with pytest.raises(ValueError):
        watch_url(LOCAL)
    assert playback_target({"id": "abc123def45"}) == watch_url("abc123def45")
