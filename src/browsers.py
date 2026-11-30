"""Detect installed browsers whose cookies yt-dlp can read."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from src.plat import IS_LINUX, IS_MACOS, IS_WINDOWS

SUPPORTED_BROWSERS: list[str] = [
    "brave", "chrome", "chromium", "edge", "firefox",
    "opera", "safari", "vivaldi", "whale", "zen",
]

_BROWSER_LABELS: dict[str, str] = {
    "brave": "Brave",
    "chrome": "Google Chrome",
    "chromium": "Chromium",
    "edge": "Microsoft Edge",
    "firefox": "Firefox",
    "opera": "Opera",
    "safari": "Safari",
    "vivaldi": "Vivaldi",
    "whale": "Naver Whale",
    "zen": "Zen",
}

# Order is detection priority: Firefox needs no keychain approval, Chromium-family does, Safari is sandboxed.
_MACOS_APP_BUNDLES: dict[str, str] = {
    "firefox": "Firefox.app",
    "brave": "Brave Browser.app",
    "chrome": "Google Chrome.app",
    "chromium": "Chromium.app",
    "edge": "Microsoft Edge.app",
    "opera": "Opera.app",
    "vivaldi": "Vivaldi.app",
    "whale": "Whale.app",
    "safari": "Safari.app",
}

_WINDOWS_EXE_PARTS: dict[str, list[tuple[str, ...]]] = {
    "brave": [
        ("BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
    ],
    "chrome": [
        ("Google", "Chrome", "Application", "chrome.exe"),
    ],
    "chromium": [
        ("Chromium", "Application", "chrome.exe"),
    ],
    "edge": [
        ("Microsoft", "Edge", "Application", "msedge.exe"),
    ],
    "firefox": [
        ("Mozilla Firefox", "firefox.exe"),
    ],
    "opera": [
        ("Opera", "launcher.exe"),
        ("Opera", "opera.exe"),
    ],
    "vivaldi": [
        ("Vivaldi", "Application", "vivaldi.exe"),
    ],
    "whale": [
        ("Naver", "Naver Whale", "Application", "whale.exe"),
    ],
}

_LINUX_EXECUTABLES: dict[str, list[str]] = {
    "brave": ["brave-browser", "brave"],
    "chrome": ["google-chrome", "google-chrome-stable"],
    "chromium": ["chromium-browser", "chromium"],
    "edge": ["microsoft-edge", "microsoft-edge-stable"],
    "firefox": ["firefox"],
    "opera": ["opera"],
    "vivaldi": ["vivaldi", "vivaldi-stable"],
    "whale": ["whale", "naver-whale"],
}


def _entry(name: str) -> dict[str, str]:
    return {"name": name, "label": _BROWSER_LABELS[name]}


def _zen_dirs() -> list[Path]:
    """Where Zen keeps its profile folders."""
    home = Path.home()
    if IS_MACOS:
        return [home / "Library" / "Application Support" / "zen" / "Profiles"]
    if IS_WINDOWS:
        appdata = os.environ.get("APPDATA")
        return [Path(appdata) / "zen" / "Profiles"] if appdata else []
    return [home / ".zen", home / ".config" / "zen", home / ".var" / "app" / "app.zen_browser.zen" / ".zen"]


def zen_profile() -> Path | None:
    """The Zen profile whose cookies changed last, across every folder Zen may use. Never opens the file."""
    found = [path for folder in _zen_dirs() for path in folder.glob("*/cookies.sqlite")]
    return max(found, key=lambda path: path.stat().st_mtime).parent if found else None


def cookie_source(name: str) -> tuple[str, ...]:
    """The browser, and for Zen the profile, to ask yt-dlp for: it does not know Zen, a Firefox with its own folder."""
    if name != "zen":
        return (name,)
    profile = zen_profile()
    if profile is None:
        raise FileNotFoundError("no Zen profile with cookies found")
    return "firefox", str(profile)


def detect_installed_browsers() -> list[dict[str, str]]:
    """Installed browsers as ``{"name": browser id, "label": display name}``, in detection priority order.

    Zen is found by its profile, however it was installed. It follows Firefox, else leads: neither needs a keychain
    prompt.
    """
    found = _detect_by_program()
    if zen_profile():
        after_firefox = next((i + 1 for i, browser in enumerate(found) if browser["name"] == "firefox"), 0)
        found.insert(after_firefox, _entry("zen"))
    return found


def _detect_by_program() -> list[dict[str, str]]:
    if IS_MACOS:
        return _detect_macos()
    if IS_WINDOWS:
        return _detect_windows()
    if IS_LINUX:
        return _detect_linux()
    return []


def _detect_macos() -> list[dict[str, str]]:
    search_dirs = [Path("/Applications"), Path.home() / "Applications"]
    return [
        _entry(name)
        for name, bundle in _MACOS_APP_BUNDLES.items()
        if any((base / bundle).exists() for base in search_dirs)
    ]


def _detect_windows() -> list[dict[str, str]]:
    roots = [
        Path(val)
        for env_var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
        if (val := os.environ.get(env_var))
    ]
    return [
        _entry(name)
        for name, parts_list in _WINDOWS_EXE_PARTS.items()
        if any((root / Path(*parts)).exists() for root in roots for parts in parts_list)
    ]


def _detect_linux() -> list[dict[str, str]]:
    return [
        _entry(name)
        for name, executables in _LINUX_EXECUTABLES.items()
        if any(shutil.which(exe) for exe in executables)
    ]


def get_browser_label(name: str) -> str:
    return _BROWSER_LABELS.get(name, name.title())


def is_auto_browser(value: str | None) -> bool:
    """True if the config value asks for auto-detection (None, empty or ``"auto"``)."""
    return value is None or value == "auto" or value == ""
