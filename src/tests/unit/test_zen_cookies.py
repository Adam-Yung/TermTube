"""Zen Browser: found by its profile folder, and read with yt-dlp's Firefox reader from that folder.

Every profile here is an empty file in a temp folder; no real browser data is touched.
"""

import os
from http.cookiejar import CookieJar
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src import browsers, cookies
from src.tui.screens.settings_modal import SettingsModal

REAL_ZEN_DIRS = browsers._zen_dirs  # taken before the suite stubs it out


@pytest.fixture
def zen(tmp_path, monkeypatch):
    """The folders Zen may use, none of them holding a profile yet."""
    dirs = [tmp_path / "zen", tmp_path / "config-zen"]
    monkeypatch.setattr(browsers, "_zen_dirs", lambda: dirs)
    monkeypatch.setattr(cookies, "_jar", None)
    return dirs


def _sign_in(zen_dir, name="abc.default", *, used_at=None):
    profile = zen_dir / name
    profile.mkdir(parents=True)
    (profile / "cookies.sqlite").write_bytes(b"")
    if used_at:
        os.utime(profile / "cookies.sqlite", (used_at, used_at))
    return profile


@pytest.mark.parametrize(
    "others, expected",
    [
        ([], ["zen"]),
        (["firefox", "chrome"], ["firefox", "zen", "chrome"]),
        (["chromium", "firefox"], ["chromium", "firefox", "zen"]),  # the order Linux detects in
        (["brave"], ["zen", "brave"]),
    ],
)
def test_zen_is_detected_by_its_profile_ahead_of_keychain_browsers(zen, monkeypatch, others, expected):
    _sign_in(zen[1])
    installed = [{"name": n, "label": n} for n in others]
    for system in ("_detect_linux", "_detect_macos", "_detect_windows"):
        monkeypatch.setattr(browsers, system, lambda: list(installed))
    assert [b["name"] for b in browsers.detect_installed_browsers()] == expected


def test_a_folder_without_a_profile_is_not_a_browser(zen):
    zen[0].mkdir()
    assert "zen" not in [b["name"] for b in browsers.detect_installed_browsers()]


def _read_with(browser):
    config = MagicMock()
    with patch.object(cookies, "resolve_browser", return_value=browser), \
         patch("yt_dlp.cookies.extract_cookies_from_browser", return_value=CookieJar()) as extract:
        return cookies.get_cookiejar(config), [c.args for c in extract.call_args_list]


def test_zen_cookies_are_read_by_the_firefox_reader_from_its_folder(zen):
    profile = _sign_in(zen[1])
    jar, calls = _read_with("zen")
    assert jar is not None and calls == [("firefox", str(profile))]


def test_the_profile_used_last_wins_over_a_leftover_one(zen):
    _sign_in(zen[0], "old.default", used_at=1_000_000)
    live = _sign_in(zen[1], "live.default", used_at=2_000_000)
    _sign_in(zen[1], "older.default", used_at=1_500_000)
    _, calls = _read_with("zen")
    assert calls == [("firefox", str(live))]


@pytest.mark.parametrize(
    "macos, windows, expected",
    [
        (True, False, ["Library/Application Support/zen/Profiles"]),
        (False, True, ["Roaming/zen/Profiles"]),
        (False, False, [".zen", ".config/zen", ".var/app/app.zen_browser.zen/.zen"]),
    ],
    ids=["macos", "windows", "linux"],
)
def test_the_folders_searched_on_each_system(tmp_path, monkeypatch, macos, windows, expected):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(browsers, "IS_MACOS", macos)
    monkeypatch.setattr(browsers, "IS_WINDOWS", windows)
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert REAL_ZEN_DIRS() == [tmp_path / part for part in expected]


def test_other_browsers_are_read_by_name(zen):
    _, calls = _read_with("chrome")
    assert calls == [("chrome",)]


def test_zen_without_a_profile_reads_nothing(zen):
    jar, calls = _read_with("zen")
    assert jar is None and calls == []


def test_the_settings_picker_offers_zen(zen):
    assert "zen" in [value for value, _ in SettingsModal._browser_options()]
