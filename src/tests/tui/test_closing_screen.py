"""A screen being closed loses its widgets before it detaches: a worker's late result must not crash the app.

Seen on the pipeline as ``WorkerFailed: NoMatches('#ch-name' on ChannelInfoPanel)`` while a channel page closed.
"""

import pytest

from src import innertube
from src.tests.fakes import silence_detail_workers, silence_empty_feed_modal
from src.tests.tui.test_playlist_page import INFO, open_page, serve, settle, vids

_AVATAR_INFO = {"channel": "Hitsify", "channel_id": "UCxxxxxxxxx", "thumbnail": "https://i.ytimg.com/a.jpg"}


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    silence_detail_workers(monkeypatch)
    silence_empty_feed_modal(monkeypatch)


async def _half_closed_page(app, pilot):
    """The channel page as it is mid-removal: still attached, the info panel's children gone."""
    screen = await open_page(app, pilot)
    await screen.query_one("#ch-info-panel").remove_children()
    assert screen.is_attached
    return screen


async def test_a_late_info_result_is_dropped(app, monkeypatch):
    serve(monkeypatch, innertube.ChannelPage(vids(2), "", INFO))
    async with app.run_test(size=(120, 36)) as pilot:
        screen = await _half_closed_page(app, pilot)
        screen._run_if_attached(screen._apply_info, (dict(_AVATAR_INFO),))
        screen._run_if_attached(screen._show_info_error, ())


async def test_a_late_avatar_is_dropped(app, monkeypatch):
    serve(monkeypatch, innertube.ChannelPage(vids(2), "", INFO))
    async with app.run_test(size=(120, 36)) as pilot:
        screen = await _half_closed_page(app, pilot)
        panel = screen.query_one("#ch-info-panel")
        panel.remove()
        await pilot.pause()
        screen._avatar_worker("ch_UCx", _AVATAR_INFO["thumbnail"], screen._info_avatar_session, panel, (20, 10))
        await settle(app, pilot)


async def test_a_late_subscription_avatar_is_dropped(app):
    async with app.run_test(size=(120, 36)) as pilot:
        await settle(app, pilot)
        screen = app.screen
        detail = screen.query_one("#detail-panel")
        cells = detail.thumbnail_cell_size()
        await detail.remove()
        screen._avatar_worker("UCxxxxxxxxx", _AVATAR_INFO["thumbnail"], screen._avatar_session, detail, cells)
        await settle(app, pilot)
