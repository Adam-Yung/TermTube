"""Wide windows: the details beside the cards of the Modern look, in frames, with the comments."""

import threading
from itertools import product

import pytest
from textual.content import Content

from src.errors import RateLimited
from src.innertube import ChannelPage
from src.innertube_comments import Comment, Comments
from src.tests.tui.layout_data import long_entries
from src.tests.tui.layout_harness import audit_screen
from src.tests.tui.test_modern_look import fit_problems, opened
from src.tests.tui.waits import settle, until
from src.tui.screens.channel_screen import ChannelScreen

pytestmark = pytest.mark.usefixtures("no_pictures")


def _refused():
    raise RateLimited("429")


def frames(app) -> list[str]:
    """The framed boxes beside the cards that are on screen, top first."""
    detail = app.screen._detail()
    ids = ("card-info", "card-about", "card-comments", "action-bar")
    return [wid for wid in ids if detail.query_one(f"#{wid}").display]


def words(app, wid: str) -> str:
    return str(app.screen.query_one(f"#{wid}").content)


THREE = Comments("ok", (
    Comment("@a[b]", "1d ago", "5", "liked [bold] this", True),
    Comment("@c", "2d ago", "", "me too"),
))


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(130, 45), (197, 66), (260, 75)], ids=str)
async def test_a_wide_window_frames_the_details_beside_the_cards(modern, monkeypatch, size):
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: THREE)
    async with modern.run_test(size=size) as pilot:
        panel = await opened(modern, pilot)
        detail = modern.screen._detail()
        assert frames(modern) == ["card-info", "card-about", "card-comments", "action-bar"]
        assert detail.region.x >= panel.region.right and 40 <= detail.outer_size.width <= 55
        await until(pilot, lambda: "@a\\[b]" in words(modern, "card-comments"))
        assert "liked \\[bold] this" in words(modern, "card-comments")
        assert "PLAY" in words(modern, "ab-actions") and "SAVE" in words(modern, "ab-actions")
        await until(pilot, lambda: not fit_problems(modern))


@pytest.mark.asyncio
async def test_late_comments_move_nothing_and_narrowing_puts_the_details_below(modern, monkeypatch):
    monkeypatch.setattr("src.tui.screens.mixins.comments.COMMENTS_DWELL_S", 60)
    async with modern.run_test(size=(160, 50)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("l")
        chosen, detail = panel.selected_entry["id"], modern.screen._detail()
        regions = [detail.query_one(f"#{wid}").region for wid in frames(modern)]
        assert "Loading" in words(modern, "card-comments")
        modern.comments.put(chosen, THREE)
        detail.refresh_comments(chosen, THREE)
        await pilot.pause()
        assert "me too" in words(modern, "card-comments")
        assert [detail.query_one(f"#{wid}").region for wid in frames(modern)] == regions
        await pilot.resize_terminal(120, 40)
        await until(pilot, lambda: frames(modern) == ["card-info", "action-bar"] and not fit_problems(modern))
        assert detail.region.y >= panel.region.bottom and panel.selected_entry["id"] == chosen


@pytest.mark.asyncio
async def test_a_short_window_and_a_row_without_comments_give_the_room_to_the_description(modern):
    async with modern.run_test(size=(160, 30)) as pilot:
        await opened(modern, pilot)
        assert frames(modern) == ["card-info", "card-about", "action-bar"]
        await pilot.resize_terminal(160, 50)
        await until(pilot, lambda: "card-comments" in frames(modern))
        await pilot.press("f2")
        await until(pilot, lambda: "card-comments" not in frames(modern))


@pytest.mark.asyncio
async def test_comments_are_asked_only_where_the_cursor_rests_and_never_after_a_rate_limit(modern, monkeypatch):
    asked: list[str] = []
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: asked.append(vid) or _refused())
    monkeypatch.setattr("src.tui.screens.mixins.comments.COMMENTS_DWELL_S", 1.0)
    async with modern.run_test(size=(160, 50)) as pilot:
        panel = await opened(modern, pilot)
        await pilot.press("l", "l", "l")
        rested = panel.selected_entry["id"]
        await until(pilot, lambda: "could not be loaded" in words(modern, "card-comments"))
        assert asked == [rested]
        await pilot.press("h")
        await pilot.pause(1.3)
        assert asked == [rested] and "could not be loaded" in words(modern, "card-comments")


@pytest.mark.asyncio
async def test_the_channel_page_frames_its_videos_too(modern, monkeypatch):
    for name in ("_load_channel_info", "_start_content_once", "_start_content_load"):
        monkeypatch.setattr(ChannelScreen, name, lambda self: None)
    async with modern.run_test(size=(197, 66)) as pilot:
        await opened(modern, pilot)
        modern.push_screen(ChannelScreen("https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw", "Chan"))
        await until(pilot, lambda: isinstance(modern.screen, ChannelScreen))
        await until(pilot, lambda: modern.screen.query_one("#ch-video-list"))
        await settle(modern, pilot)
        screen = modern.screen
        screen._show_first_page(screen._content_session, ChannelPage(long_entries(30)))
        await until(pilot, lambda: "No comments" in words(modern, "card-comments"))
        assert screen._detail().region.x >= screen._list().region.right
        assert audit_screen(screen, dialog=None) == []


@pytest.mark.asyncio
async def test_a_stale_answer_changes_nothing(modern, monkeypatch):
    monkeypatch.setattr("src.tui.screens.mixins.comments.COMMENTS_DWELL_S", 60)
    async with modern.run_test(size=(160, 50)) as pilot:
        await opened(modern, pilot)
        before = words(modern, "card-comments")
        modern.screen._detail().refresh_comments("another-video", THREE)
        await pilot.pause()
        assert words(modern, "card-comments") == before


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(120, 40), (160, 30)], ids=str)
async def test_nothing_is_asked_where_no_comments_frame_shows(modern, monkeypatch, size):
    asked: list[str] = []
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: asked.append(vid) or THREE)
    monkeypatch.setattr("src.tui.screens.mixins.comments.COMMENTS_DWELL_S", 0.05)
    async with modern.run_test(size=size) as pilot:
        await opened(modern, pilot)
        await pilot.press("l")
        await pilot.pause(0.4)
        assert asked == []


@pytest.mark.asyncio
async def test_a_change_of_look_while_comments_load_is_harmless(modern, monkeypatch):
    asked, release = threading.Event(), threading.Event()
    monkeypatch.setattr("src.innertube_comments.fetch_comments",
                        lambda vid: (asked.set(), release.wait(30), THREE)[-1])
    monkeypatch.setattr("src.tui.screens.mixins.comments.COMMENTS_DWELL_S", 0.05)
    async with modern.run_test(size=(160, 50)) as pilot:
        await until(pilot, asked.is_set)  # not opened(): it waits for every worker, this held one too
        await modern.screen._switch_look("classic")
        release.set()
        await until(pilot, lambda: all(w.is_finished for w in modern.workers if w.group == "comments"))
        await pilot.pause(0.2)
        assert modern.is_running and modern.screen._look == "classic"


@pytest.mark.asyncio
async def test_an_answer_that_arrived_during_the_dwell_is_painted(modern, monkeypatch):
    monkeypatch.setattr("src.tui.screens.mixins.comments.COMMENTS_DWELL_S", 1.0)
    async with modern.run_test(size=(160, 50)) as pilot:
        await until(pilot, lambda: "Loading" in words(modern, "card-comments"))
        modern.comments.put(modern.screen._detail().current_id, THREE)
        await until(pilot, lambda: "me too" in words(modern, "card-comments"))



@pytest.mark.asyncio
async def test_a_short_wide_window_shortens_the_description_before_the_keys(modern):
    async with modern.run_test(size=(160, 30)) as pilot:
        await opened(modern, pilot)
        keys = words(modern, "ab-actions")
        assert "Filter" in keys and "…" not in keys


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(130, 45), (197, 66), (260, 75)], ids=str)
async def test_the_keys_of_the_framed_column_stand_in_columns(modern, size):
    async with modern.run_test(size=size) as pilot:
        await opened(modern, pilot)
        lines = [Content.from_markup(line).plain for line in words(modern, "ab-actions").split("\n")]
        labels = dict(modern.screen.panel_hints())
        starts: dict[int, set[str]] = {}
        for line, (key, label) in product(lines, labels.items()):
            at = line.find(f"{key} {label}".split()[0] + " ")
            if at >= 0 and label in line[at:]:
                starts.setdefault(line.index(label, at), set()).add(label)
        assert len(starts) <= 3 and sum(map(len, starts.values())) == len(labels)


MANY = Comments("ok", tuple(Comment(f"@n{n}", "1d ago", "", "a few words " * 8) for n in range(20)))


def focused(app) -> str:
    return app.focused.id


@pytest.mark.asyncio
async def test_tab_reads_the_boxes_with_more_to_show_and_escape_returns(modern, monkeypatch):
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: MANY)
    async with modern.run_test(size=(160, 50)) as pilot:
        panel = await opened(modern, pilot)
        box = modern.screen.query_one("#card-comments")
        await until(pilot, lambda: box.has_more and "@n19" in words(modern, "card-comments"))
        chosen = panel.selected_entry["id"]
        await pilot.press("tab")
        assert focused(modern) == "card-comments"
        await pilot.press("j", "j", "j", "l")
        await pilot.pause(0.3)
        assert box.scroll_y > 0 and panel.selected_entry["id"] == chosen, "the box scrolls, the cards stay"
        await pilot.press("G")
        await until(pilot, lambda: box.scroll_y == box.max_scroll_y)
        await pilot.press("escape")
        assert panel.list_has_focus()
        round_trip = []
        for _ in range(len(modern.screen._detail().boxes()) + 1):
            await pilot.press("tab")
            round_trip.append(focused(modern))
        assert round_trip[-1] == "list-view" and round_trip[0] == "card-comments"
        await pilot.press("l")
        await pilot.pause(0.2)
        assert panel.selected_entry["id"] != chosen and box.scroll_y == 0, "a new video starts at the top"


@pytest.mark.asyncio
async def test_tab_goes_on_from_the_boxes_to_the_side_list(modern, monkeypatch):
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: MANY)
    async with modern.run_test(size=(160, 50)) as pilot:
        await opened(modern, pilot, "f4")
        await until(pilot, lambda: modern.screen._detail().boxes())
        seen = []
        for _ in range(len(modern.screen._detail().boxes()) + 2):
            await pilot.press("tab")
            seen.append(focused(modern))
        assert seen[-2:] == ["library-rail", "list-view"] and seen[0].startswith("card-")


@pytest.mark.asyncio
async def test_a_box_that_goes_away_gives_the_keys_back(modern, monkeypatch):
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: MANY)
    async with modern.run_test(size=(160, 50)) as pilot:
        panel = await opened(modern, pilot)
        await until(pilot, lambda: modern.screen.query_one("#card-comments").has_more)
        await pilot.press("tab")
        await pilot.resize_terminal(120, 40)
        await until(pilot, panel.list_has_focus)


def paged(monkeypatch, answer) -> list[str]:
    """The first page says there is a next one; ``answer`` gives it. Returns the tokens asked for."""
    asked: list[str] = []
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: MANY._replace(more="page2"))
    monkeypatch.setattr("src.innertube_comments.fetch_more", lambda token: asked.append(token) or answer())
    return asked


async def at_the_comments(app, pilot):
    await opened(app, pilot)
    box = app.screen.query_one("#card-comments")
    await until(pilot, lambda: box.has_more and "@n19" in words(app, "card-comments"))
    await pilot.press("tab")
    return box


@pytest.mark.asyncio
async def test_the_next_comments_are_read_once_and_only_near_the_end(modern, monkeypatch):
    asked = paged(monkeypatch, lambda: Comments("ok", (Comment("@later", "1d ago", "", "the second page"),)))
    async with modern.run_test(size=(160, 50)) as pilot:
        box = await at_the_comments(modern, pilot)
        await pilot.press("j")
        await pilot.pause(0.3)
        assert asked == [], "not before the reader is near the end"
        await pilot.press("G")
        await until(pilot, lambda: "@later" in words(modern, "card-comments"))
        assert box.scroll_y > 0 and "@n0" in words(modern, "card-comments"), "added below, the place is kept"
        await pilot.press("G")
        await pilot.pause(0.3)
        assert asked == ["page2"]


@pytest.mark.asyncio
async def test_a_refused_next_page_is_said_and_ends_the_asking(modern, monkeypatch):
    asked = paged(monkeypatch, _refused)
    async with modern.run_test(size=(160, 50)) as pilot:
        await at_the_comments(modern, pilot)
        await pilot.press("G")
        await until(pilot, lambda: "More comments could not" in words(modern, "card-comments"))
        await pilot.press("g", "G")
        await pilot.pause(0.3)
        assert asked == ["page2"] and modern.comments.blocked and "@n19" in words(modern, "card-comments")


@pytest.mark.asyncio
async def test_a_click_on_a_box_with_nothing_more_leaves_the_keys_with_the_cards(modern):
    async with modern.run_test(size=(160, 50)) as pilot:
        panel = await opened(modern, pilot)
        assert not modern.screen.query_one("#card-info").has_more
        await pilot.click("#card-info")
        await pilot.pause()
        assert panel.list_has_focus()


@pytest.mark.asyncio
@pytest.mark.parametrize(("theme", "bright"), [("crimson", "#FF6666"), ("ocean", "#0EA5E9")])
async def test_the_box_that_has_the_keys_has_a_bright_frame(modern, monkeypatch, theme, bright):
    monkeypatch.setattr("src.innertube_comments.fetch_comments", lambda vid: MANY)
    modern.config.set("theme", theme)
    async with modern.run_test(size=(160, 50)) as pilot:
        box = await at_the_comments(modern, pilot)
        await pilot.pause()
        assert box.styles.border_top[1].hex == bright


@pytest.mark.asyncio
async def test_no_second_request_goes_out_while_one_is_on_its_way(modern, monkeypatch):
    release = threading.Event()
    asked = paged(monkeypatch, lambda: (release.wait(30), Comments("ok"))[-1])
    async with modern.run_test(size=(160, 50)) as pilot:
        box = await at_the_comments(modern, pilot)
        await pilot.press("G")
        await until(pilot, lambda: asked)
        await pilot.press("escape", "l")
        await until(pilot, lambda: box.scroll_y == 0 and box.has_more and "@n19" in words(modern, "card-comments"))
        await pilot.press("tab", "G")
        await pilot.pause(0.3)
        assert asked == ["page2"]
        release.set()
        await until(pilot, lambda: not modern.comments.loading)
