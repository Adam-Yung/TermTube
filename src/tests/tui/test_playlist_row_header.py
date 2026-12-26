"""A Home playlist row has no thumbnail or description from yt-dlp: focusing it reads them from the playlist header."""

import time

from src import innertube
from src.tui.screens.mixins.detail_focus import _needs_playlist_header

ROW = {"id": "PLabcdefghij", "title": "Jazz", "_is_playlist": True, "_type": "playlist", "thumbnail": ""}


def test_which_rows_need_the_header():
    assert _needs_playlist_header(ROW)
    assert not _needs_playlist_header({**ROW, "id": "RDabcdefghijk"})  # a Mix row carries its first video's thumbnail
    assert not _needs_playlist_header({**ROW, "thumbnail": "u"})  # search and channel rows already have one
    assert not _needs_playlist_header({**ROW, "_header_read": True})
    assert not _needs_playlist_header({"id": "abcdefghijk", "title": "v"})


async def _wait_for(pilot, check, seen=str):
    """Wait for a state, not for a fixed time: the load and the header worker are slow on a busy machine."""
    deadline = time.monotonic() + 20
    while not check():
        assert time.monotonic() < deadline, f"condition never became true: {seen()}"
        await pilot.pause(0.05)


def _row(panel):
    return next((e for e in panel.visited_entries() if e["id"] == ROW["id"]), {})


def _state(screen):
    return f"cursor on {screen._detail().current_id}, row {_row(screen._list())}"


def _home_settled(app):
    """Home is loaded and its own first highlight handled: one arriving later would take the focus away again."""
    return app.screen._detail().current_id == "vid00000001" and not list(app.workers)


async def test_focusing_a_playlist_row_fills_its_thumbnail_and_description(app, monkeypatch):
    info = {"thumbnail": "https://i.ytimg.com/pl.jpg", "description": "Smooth tunes", "video_count": 12}
    monkeypatch.setattr(innertube, "fetch_playlist_page", lambda pid, token="": innertube.ChannelPage([], "", info))
    async with app.run_test(size=(120, 40)) as pilot:
        screen = app.screen
        panel = screen._list()
        await _wait_for(pilot, lambda: _home_settled(app), lambda: _state(screen))
        panel.add_entries([dict(ROW)])
        # The real cursor: a row focused behind its back loses to the next highlight.
        panel.load_page(panel.page_of(ROW["id"]), focus_id=ROW["id"])
        await _wait_for(pilot, lambda: _row(panel).get("playlist_count"), lambda: _state(screen))
        merged = _row(panel)
        assert merged["thumbnail"] == info["thumbnail"]
        assert merged["description"] == "Smooth tunes"
        assert merged["playlist_count"] == 12
