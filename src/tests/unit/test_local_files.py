"""Local listing: one folder, media files as rows, folders as rows to open, hidden and unreadable entries left out."""

import os
import sys
from functools import partial

import pytest

from src import local_files


def touch(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def titles(listing):
    return [e["title"] for e in listing.entries]


def test_lists_parent_then_folders_then_media_files_sorted_and_skips_the_rest(tmp_path):
    root = tmp_path / "root"
    touch(root / "b song.MP3")
    touch(root / "A clip.mkv")
    touch(root / "notes.txt")
    touch(root / ".hidden.mp4")
    (root / "Zeta").mkdir()
    (root / "alpha").mkdir()
    (root / ".git").mkdir()
    listing = local_files.list_folder(root)
    assert titles(listing) == ["..", "alpha", "Zeta", "A clip.mkv", "b song.MP3"]
    parent, alpha = listing.entries[0], listing.entries[1]
    assert parent["_is_folder"] and parent["_local_path"] == str(tmp_path)
    assert alpha["_is_folder"] and alpha["id"].startswith("__dir__")
    clip, song = listing.entries[3], listing.entries[4]
    assert clip["_local_type"] == "video" and song["_local_type"] == "audio"
    assert clip["_local_path"] == str(root / "A clip.mkv") and clip["_size"] == 1
    assert local_files.is_local_id(clip["id"]) and not clip.get("_is_folder")


def test_filesystem_root_has_no_parent_row(tmp_path):
    anchor = os.path.abspath(os.sep)
    listing = local_files.list_folder(anchor, cancelled=lambda: True)
    assert all(e["title"] != ".." for e in listing.entries)


def test_id_changes_when_the_file_changes_so_caches_read_it_again(tmp_path):
    media = touch(tmp_path / "a.mp4", b"one")
    first = local_files.list_folder(tmp_path).entries[-1]["id"]
    media.write_bytes(b"longer content")
    second = local_files.list_folder(tmp_path).entries[-1]["id"]
    assert first != second and local_files.is_local_id(second)
    assert not local_files.is_local_id("dQw4w9WgXcQ") and not local_files.is_local_id("")


def test_unreadable_or_missing_folder_reports_a_reason_instead_of_raising(tmp_path):
    listing = local_files.list_folder(tmp_path / "gone")
    assert listing.error and listing.entries[0]["title"] == ".."


def test_cancelled_listing_stops_early(tmp_path):
    for n in range(5):
        touch(tmp_path / f"{n}.mp3")
    assert [e for e in local_files.list_folder(tmp_path, cancelled=lambda: True).entries if not e["_is_folder"]] == []


@pytest.mark.skipif(sys.platform == "win32", reason="Windows forbids newlines, colons and bars in names")
def test_hostile_names_keep_the_raw_path_but_show_a_clean_title(tmp_path):
    name = "-[bold red]x\nrm -rf ~ https:||evil.mp4"
    media = touch(tmp_path / name)
    entry = local_files.list_folder(tmp_path).entries[-1]
    assert entry["_local_path"] == str(media)
    assert "\n" not in entry["title"] and entry["title"].startswith("-[bold red]x ")


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges on Windows")
def test_symlinked_folder_is_a_row_and_a_loop_cannot_hang_the_listing(tmp_path):
    (tmp_path / "loop").symlink_to(tmp_path)
    touch(tmp_path / "a.mp3")
    listing = local_files.list_folder(tmp_path / "loop")
    assert "loop" in titles(listing) and "a.mp3" in titles(listing)


def test_folder_tracks_are_the_media_files_directly_inside(tmp_path):
    touch(tmp_path / "1.mp3")
    touch(tmp_path / "sub" / "2.mp3")
    touch(tmp_path / "cover.jpg")
    tracks, reason = local_files.folder_tracks(str(tmp_path))
    assert [t["title"] for t in tracks] == ["1.mp3"] and reason == ""
    assert local_files.folder_tracks(str(tmp_path / "empty-none"))[0] == []


def _cwd_gone():
    raise FileNotFoundError


def test_launch_dir_is_captured_once_and_falls_back_to_home(tmp_path, monkeypatch):
    monkeypatch.setattr(local_files, "_launch_dir", None)
    monkeypatch.chdir(tmp_path)
    local_files.capture_launch_dir()
    monkeypatch.chdir(tmp_path.parent)
    assert local_files.launch_dir() == tmp_path.resolve()

    monkeypatch.setattr(local_files, "_launch_dir", None)
    monkeypatch.setattr(local_files.os, "getcwd", _cwd_gone)
    monkeypatch.setattr(local_files.Path, "home", classmethod(lambda cls: tmp_path))
    local_files.capture_launch_dir()
    assert local_files.launch_dir() == tmp_path


def test_main_captures_the_launch_dir_before_anything_else(monkeypatch):
    from src import main

    order = []
    monkeypatch.setattr(local_files, "capture_launch_dir", lambda: order.append("capture"))
    monkeypatch.setattr(main, "_parser", lambda: order.append("parse") or pytest.fail("stop"))
    with pytest.raises(BaseException):
        main.main()
    assert order[:2] == ["capture", "parse"]


def test_a_given_directory_is_the_launch_dir_with_tilde_and_relative_paths_resolved(tmp_path, monkeypatch):
    (tmp_path / "music").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    for given, expected in (("music", tmp_path / "music"), ("~/music", tmp_path / "music"), (".", tmp_path)):
        local_files.capture_launch_dir(given)
        assert local_files.launch_dir().resolve() == expected.resolve()
        assert local_files.opened_dir()
    local_files.capture_launch_dir()
    assert not local_files.opened_dir()


def _scandir_but_locked(real_scandir, path):
    if os.path.basename(path) == "locked":
        raise PermissionError(13, "Permission denied")
    return real_scandir(path)


@pytest.mark.parametrize("name", ["missing", "file.mp3", "locked"])
def test_a_directory_that_cannot_be_listed_is_refused_in_one_line(tmp_path, monkeypatch, name):
    touch(tmp_path / "file.mp3")
    (tmp_path / "locked").mkdir()
    monkeypatch.setattr(local_files.os, "scandir", partial(_scandir_but_locked, os.scandir))
    before = local_files.launch_dir()
    with pytest.raises(ValueError) as caught:
        local_files.capture_launch_dir(str(tmp_path / name))
    assert name in str(caught.value) and "\n" not in str(caught.value)
    assert local_files.launch_dir() == before and not local_files.opened_dir()


def test_show_hidden_lists_dot_files_and_folders(tmp_path):
    touch(tmp_path / ".secret.mp3")
    (tmp_path / ".cache").mkdir()
    touch(tmp_path / "plain.mp3")
    assert titles(local_files.list_folder(tmp_path)) == ["..", "plain.mp3"]
    assert titles(local_files.list_folder(tmp_path, show_hidden=True)) == ["..", ".cache", ".secret.mp3", "plain.mp3"]


def test_folder_tracks_follow_show_hidden(tmp_path):
    touch(tmp_path / ".secret.mp3")
    assert local_files.folder_tracks(str(tmp_path))[0] == []
    assert [e["title"] for e in local_files.folder_tracks(str(tmp_path), show_hidden=True)[0]] == [".secret.mp3"]


def walked(root, **kwargs):
    seen = []
    capped = local_files.walk(root, on_batch=seen.extend, **kwargs)
    return [rel for rel, _path, _folder in seen], capped


def test_walk_is_breadth_first_and_keeps_only_folders_and_media(tmp_path):
    touch(tmp_path / "top.mp3")
    touch(tmp_path / "notes.txt")
    touch(tmp_path / "a" / "deep" / "x.mkv")
    touch(tmp_path / "a" / "mid.flac")
    (tmp_path / "b").mkdir()
    rels, capped = walked(tmp_path)
    assert rels == ["a", "b", "top.mp3", "a/deep", "a/mid.flac", "a/deep/x.mkv"] and not capped


def test_walk_rows_carry_absolute_path_and_folder_flag(tmp_path):
    touch(tmp_path / "a" / "x.mp3")
    seen = []
    local_files.walk(tmp_path, on_batch=seen.extend)
    assert seen == [("a", str(tmp_path / "a"), True), ("a/x.mp3", str(tmp_path / "a" / "x.mp3"), False)]


def test_walk_hidden_follows_the_flag_and_skips_hidden_subtrees(tmp_path):
    touch(tmp_path / ".git" / "pack.mp3")
    touch(tmp_path / ".dot.mp3")
    assert walked(tmp_path)[0] == []
    assert walked(tmp_path, show_hidden=True)[0] == [".git", ".dot.mp3", ".git/pack.mp3"]


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges on Windows")
def test_walk_lists_a_symlinked_folder_but_never_enters_it(tmp_path):
    touch(tmp_path / "real" / "a.mp3")
    (tmp_path / "real" / "loop").symlink_to(tmp_path)
    rels, capped = walked(tmp_path)
    assert rels == ["real", "real/loop", "real/a.mp3"] and not capped


def test_walk_stops_at_the_entry_cap_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(local_files, "_WALK_MAX_ENTRIES", 3)
    for name in "abcde":
        touch(tmp_path / f"{name}.mp3")
    rels, capped = walked(tmp_path)
    assert len(rels) == 3 and capped


def test_walk_does_not_go_below_the_depth_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(local_files, "_WALK_MAX_DEPTH", 1)
    touch(tmp_path / "a" / "b" / "c.mp3")
    rels, capped = walked(tmp_path)
    assert rels == ["a", "a/b"] and capped


def test_walk_depth_cap_skips_only_the_deep_branch_not_its_siblings(tmp_path, monkeypatch):
    monkeypatch.setattr(local_files, "_WALK_MAX_DEPTH", 1)
    touch(tmp_path / "a" / "b" / "x.mp3")
    touch(tmp_path / "z" / "y.mp3")
    rels, capped = walked(tmp_path)
    assert "z/y.mp3" in rels and "a/b/x.mp3" not in rels and capped


def test_walk_batches_and_cancels(tmp_path, monkeypatch):
    monkeypatch.setattr(local_files, "_WALK_BATCH", 2)
    for name in "abcde":
        touch(tmp_path / f"{name}.mp3")
    sizes = []
    local_files.walk(tmp_path, on_batch=lambda b: sizes.append(len(b)))
    assert sizes == [2, 2, 1]
    assert walked(tmp_path, cancelled=lambda: True)[0] == []


def test_walk_of_an_unreadable_root_is_empty(tmp_path):
    assert walked(tmp_path / "gone") == ([], False)
