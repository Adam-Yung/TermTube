"""Every focused YouTube video gets its stream resolved ahead of play, whatever its details already hold."""

import pytest

from src.tests.fakes import silence_empty_feed_modal
from src.tests.tui.waits import settle, until

pytestmark = pytest.mark.usefixtures("temp_history")


@pytest.fixture
def requested(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr("src.streams.request_prefetch", lambda vid, config: calls.append(vid))
    silence_empty_feed_modal(monkeypatch)
    return calls


async def _focus(app, pilot, entry):
    app.screen._focus_video(entry)
    await pilot.pause(0.6)


@pytest.mark.parametrize(
    "entry, wanted",
    [
        ({"id": "AAAAAAAAAAA", "title": "t", "description": "already known"}, ["AAAAAAAAAAA"]),
        ({"id": "BBBBBBBBBBB", "title": "t"}, ["BBBBBBBBBBB"]),
        ({"id": "PLxxxxxxxxx", "title": "t", "_is_playlist": True, "thumbnail": "x"}, []),
        ({"id": "UCxxxxxxxxx", "title": "t", "_is_channel": True}, []),
        ({"id": "__folder__", "title": "t"}, []),
        ({"id": "local-abc", "title": "t", "_local_path": "/tmp/a.mp4"}, []),
    ],
    ids=["has-description", "no-description", "playlist", "channel", "placeholder", "local-file"],
)
async def test_focusing_a_row_prefetches_only_youtube_videos(app, requested, monkeypatch, entry, wanted):
    monkeypatch.setattr("src.innertube.fetch_video_details", lambda vid: None)
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        await until(pilot, lambda: requested)  # the first Home row, so it cannot arrive after the clear
        requested.clear()
        await _focus(app, pilot, entry)
        if wanted:
            await until(pilot, lambda: requested)
    assert requested == wanted
