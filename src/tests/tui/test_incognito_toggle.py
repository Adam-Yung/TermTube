"""Ctrl+N turns incognito on and off from anywhere, and the screen says which it is."""

from __future__ import annotations

import pytest
from textual.widgets import Static

from src import history
from src.tui.app import TermTubeApp
from src.tui.screens.search_modal import SearchModal
from src.tui.screens.watch_modal import WatchModal
from src.tui.widgets.app_header import AppHeader


def title(app):
    main = next(s for s in app.screen_stack if s.query(AppHeader))
    return str(main.query_one("#header-title", Static).render())


@pytest.mark.parametrize("opens", [(), ("q",), ("slash",)], ids=["main", "queue", "search"])
async def test_ctrl_n_toggles_incognito_and_the_header_shows_it(quiet_app, opens):
    app: TermTubeApp = quiet_app
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(0.3)
        await pilot.press(*opens)
        await pilot.pause(0.3)
        assert isinstance(app.screen, SearchModal) == (opens == ("slash",))
        await pilot.press("ctrl+n")
        await pilot.pause(0.1)
        assert app.config.incognito and app.has_class("incognito") and "Incognito" in title(app)
        await pilot.press("ctrl+n")
        await pilot.pause(0.1)
        assert not app.config.incognito and not app.has_class("incognito") and "Incognito" not in title(app)


async def test_a_download_started_while_incognito_says_it_is_saved_anyway(quiet_app, monkeypatch):
    from src.tui.screens.download_modal import DownloadModal

    notices = []
    monkeypatch.setattr(DownloadModal, "notify", lambda self, message, **_: notices.append(message))
    async with quiet_app.run_test(size=(100, 30)) as pilot:
        await pilot.press("ctrl+n")
        quiet_app.push_screen(DownloadModal("AAAAAAAAAAA", {"id": "AAAAAAAAAAA", "title": "t"}))
        await pilot.pause(0.3)
        quiet_app.pop_screen()
        await pilot.press("ctrl+n")
    assert any("incognito" in n.lower() for n in notices)


async def test_a_play_begun_incognito_is_not_recorded_when_the_mode_is_left_while_it_buffers(quiet_app, temp_history):
    app: TermTubeApp = quiet_app
    entry = {"id": "AAAAAAAAAAA", "title": "t", "duration": 600}
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.press("ctrl+n")
        app.audio.play_audio(entry)
        video = WatchModal({**entry, "id": "BBBBBBBBBBB"})
        app.push_screen(video)
        await pilot.pause(0.2)
        await pilot.press("ctrl+n")
        app.audio._publish_progress(app.audio._session, 30.0, 600.0, False)
        video._on_spawn(None, 1)
        app.audio.stop_audio()
    assert history.get("AAAAAAAAAAA") is None and history.get("BBBBBBBBBBB") is None


async def test_a_search_submitted_incognito_is_fetched_with_a_cache_that_never_writes(quiet_app, monkeypatch):
    given = []
    monkeypatch.setattr("src.ytdlp.fetch_search_batch", lambda query, config, cache, **_: given.append(cache) or [])
    async with quiet_app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(0.3)
        await pilot.press("ctrl+n")
        quiet_app.screen._on_search_query("secret")
        await pilot.pause(0.3)
        await pilot.press("ctrl+n")
    assert given and given[0] is not quiet_app.cache and given[0]._private()
