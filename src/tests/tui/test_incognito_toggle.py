"""Ctrl+N turns incognito on and off from anywhere, and the screen says which it is."""

from __future__ import annotations

import pytest
from textual.widgets import Static

from src.tui.app import TermTubeApp
from src.tui.screens.search_modal import SearchModal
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
    assert any("incognito" in n.lower() for n in notices)
