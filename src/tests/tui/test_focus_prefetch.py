"""Every focused YouTube video gets its stream resolved ahead of play, whatever its details already hold."""

from unittest.mock import Mock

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


async def test_focus_completes_a_snippet(app, requested, monkeypatch):
    meta = {"description": "Full text", "view_count": 42, "upload_date": "20260101", "_innertube": True}
    monkeypatch.setattr("src.innertube.fetch_video_details", lambda vid: meta)
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        await _focus(app, pilot, {"id": "AAAAAAAAAAA", "description": "Snippet"})
        assert app.screen._detail().last_entry.items() >= meta.items()


async def test_empty_reply_finishes_loading_about(app, requested, monkeypatch):
    monkeypatch.setattr("src.innertube.fetch_video_details", lambda vid: None)
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        await _focus(app, pilot, {"id": "AAAAAAAAAAA"})
        assert not str(app.screen.query_one("#video-desc").content)


async def test_modern_about_finishes_when_a_video_has_no_description(app, requested, monkeypatch):
    app.config.set("look", "modern")
    monkeypatch.setattr("src.innertube.fetch_video_details", lambda vid: {"_innertube": True, "view_count": 0})
    async with app.run_test(size=(150, 45)) as pilot:
        await settle(app, pilot)
        await _focus(app, pilot, {"id": "AAAAAAAAAAA", "view_count": 10})
        detail = app.screen._detail()
        assert detail.last_entry["view_count"] == 0
        app.screen._focus_video(detail.last_entry)
        assert not str(detail.query_one("#card-about").content)


async def test_modern_focus_skips_the_detail_thumbnail_and_known_metadata(app, requested, monkeypatch):
    app.config.set("look", "modern")
    monkeypatch.setattr("src.innertube.fetch_video_details", lambda vid: None)
    async with app.run_test(size=(150, 45)) as pilot:
        await settle(app, pilot)
        paths = Mock()
        monkeypatch.setattr("src.tui.screens.mixins.detail_focus._thumb_path", paths)
        app.screen._focus_video({"id": "AAAAAAAAAAA", "_innertube": True})
        paths.assert_not_called()
        assert app.screen._thumb_dwell_timer is None and app.screen._focus_dwell_timer is None


async def test_a_focus_reply_handed_to_the_ui_after_a_move_is_ignored(app, requested, monkeypatch):
    from unittest.mock import Mock

    monkeypatch.setattr("src.innertube.fetch_video_details", lambda vid: {"description": "stale"})
    async with app.run_test(size=(100, 30)) as pilot:
        await settle(app, pilot)
        screen = app.screen
        screen._cancel_pending_focus_and_thumb()
        entry = {"id": "AAAAAAAAAAA"}
        screen._detail().update_basic(entry)
        update = Mock()
        monkeypatch.setattr(screen._list(), "update_entry_by_id", update)
        monkeypatch.setattr(screen, "_worker_start", lambda: None)
        monkeypatch.setattr(screen, "_worker_end", lambda: None)
        with monkeypatch.context() as patch:
            post = Mock()
            patch.setattr(app, "call_from_thread", post)
            await screen._detail_worker(entry["id"], entry, screen._focus_session).wait()
        screen._cancel_pending_focus_and_thumb()
        assert post.called
        for call in post.call_args_list:
            callback, *args = call.args
            callback(*args)
        update.assert_not_called()
        assert screen._detail().last_entry == entry
