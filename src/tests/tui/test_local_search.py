"""`/` on the Local tab: fuzzy search of the folders and media files under the current folder, no network."""

import os

import pytest

from src import innertube, local_files
from src.tests.fakes import silence_detail_workers
from src.tests.tui.test_local_tab import highlighted, open_local, titles
from src.tests.tui.waits import until
from src.tui.screens.local_search_modal import LocalSearchModal
from src.tui.screens.search_modal import SearchModal

# Brackets read as markup, a backslash as an escape; Windows allows no backslash in a name.
ODD_NAME = "b [_x].mp3" if os.name == "nt" else "a\\b [_x].mp3"


@pytest.fixture
def tree(tmp_path, monkeypatch):
    root = tmp_path / "start"
    (root / "Albums" / "Rock").mkdir(parents=True)
    (root / "Albums" / "Rock" / "deep song.mp3").write_bytes(b"d")
    (root / ".hidden").mkdir()
    (root / ".hidden" / "secret tune.mp3").write_bytes(b"s")
    (root / "clip.mp4").write_bytes(b"c")
    (root / "Song [dQw4w9WgXcQ].mp4").write_bytes(b"s")
    (root / ODD_NAME).write_bytes(b"s")
    monkeypatch.setattr(local_files, "_launch_dir", root)
    monkeypatch.setattr(innertube, "fetch_suggestions", lambda _q: pytest.fail("local search must stay offline"))
    return root


def rel_rows(modal):
    return [os.path.relpath(p, modal._root) for p in modal._candidates]


async def search_for(app, pilot, query):
    await pilot.press("/")
    await until(pilot, lambda: isinstance(app.screen, LocalSearchModal))
    await until(pilot, lambda: app.screen._walk_done)
    await pilot.press(*query)
    await until(pilot, lambda: app.screen._query == query and app.screen._shown_query == query)


async def test_slash_on_local_opens_the_local_search_and_finds_nested_files(app, tree, monkeypatch):
    silence_detail_workers(monkeypatch)
    async with app.run_test(size=(120, 40)) as pilot:
        await open_local(app, pilot)
        await search_for(app, pilot, "deep")
        assert rel_rows(app.screen) == [os.path.join("Albums", "Rock", "deep song.mp3")]


async def test_enter_on_a_nested_file_opens_its_folder_with_the_cursor_on_it(app, tree, monkeypatch):
    silence_detail_workers(monkeypatch)
    async with app.run_test(size=(120, 40)) as pilot:
        await open_local(app, pilot)
        await search_for(app, pilot, "deep")
        await pilot.press("enter")
        await until(pilot, lambda: (highlighted(app) or {}).get("title") == "deep song.mp3")
        assert app.screen._local_dir == tree / "Albums" / "Rock"


async def test_enter_on_a_folder_opens_it(app, tree, monkeypatch):
    silence_detail_workers(monkeypatch)
    async with app.run_test(size=(120, 40)) as pilot:
        await open_local(app, pilot)
        await search_for(app, pilot, "rock")
        await pilot.press("enter")
        await until(pilot, lambda: app.screen._local_dir == tree / "Albums" / "Rock")
        await until(pilot, lambda: "deep song.mp3" in titles(app))


async def test_hidden_entries_follow_the_setting(app, tree, monkeypatch):
    silence_detail_workers(monkeypatch)
    async with app.run_test(size=(120, 40)) as pilot:
        await open_local(app, pilot)
        await search_for(app, pilot, "secret")
        assert rel_rows(app.screen) == []
        await pilot.press("escape")
        await until(pilot, lambda: not isinstance(app.screen, LocalSearchModal))
        app.config.set("local_show_hidden", True)
        await search_for(app, pilot, "secret")
        assert rel_rows(app.screen) == [os.path.join(".hidden", "secret tune.mp3")]


async def test_slash_elsewhere_still_opens_the_youtube_search(app, tree):
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(0.5)
        await pilot.press("/")
        await until(pilot, lambda: isinstance(app.screen, SearchModal))


async def test_names_with_brackets_and_backslashes_show_literally(app, tree, monkeypatch):
    silence_detail_workers(monkeypatch)
    async with app.run_test(size=(120, 40)) as pilot:
        await open_local(app, pilot)
        for query, name in (("song", "Song [dQw4w9WgXcQ].mp4"), ("b_x", ODD_NAME)):
            await search_for(app, pilot, query)
            plain = [app.screen._row_text(i, c).plain for i, c in enumerate(app.screen._candidates)]
            assert any(name in row for row in plain), plain
            await pilot.press("escape")
            await until(pilot, lambda: not isinstance(app.screen, LocalSearchModal))


async def test_enter_right_after_typing_picks_from_the_typed_query(app, tree, monkeypatch):
    silence_detail_workers(monkeypatch)
    async with app.run_test(size=(120, 40)) as pilot:
        await open_local(app, pilot)
        await pilot.press("/")
        await until(pilot, lambda: isinstance(app.screen, LocalSearchModal) and app.screen._walk_done)
        await pilot.press(*"deep", "enter")
        await until(pilot, lambda: (highlighted(app) or {}).get("title") == "deep song.mp3")
