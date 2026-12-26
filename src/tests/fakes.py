"""Stand-ins shared by more than one test module."""

import importlib
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch


def mock_ydl(return_code=0) -> MagicMock:
    """A YoutubeDL that works as a context manager and whose ``download`` returns ``return_code``."""
    ydl = MagicMock()
    ydl.download.return_value = return_code
    ydl.__enter__ = MagicMock(return_value=ydl)
    ydl.__exit__ = MagicMock(return_value=False)
    return ydl


class YdlBuilder:
    """Stands in for the YoutubeDL class: hands out one instance and keeps the options it was built with."""

    def __init__(self, ydl):
        self.ydl, self.opts = ydl, {}

    def __call__(self, opts):
        self.opts.update(opts)
        return self.ydl


@contextmanager
def downloading_with(ydl):
    """Run ``src.downloads`` against ``ydl``; yields the builder that records the options."""
    builder = YdlBuilder(ydl)
    with patch("src.downloads.yt_dlp.YoutubeDL", side_effect=builder), \
            patch("src.downloads.base_opts", return_value={}):
        yield builder


def download_config(tmp_path) -> MagicMock:
    """A config with the attributes the download functions read."""
    cfg = MagicMock()
    cfg.video_dir = tmp_path / "videos"
    cfg.audio_dir = tmp_path / "audio"
    cfg.video_format = "%(title)s.%(ext)s"
    cfg.audio_format = "%(title)s.%(ext)s"
    cfg.preferred_quality = "1080"
    cfg.cookies_file = None
    return cfg


def run_in_threads(target, count: int) -> None:
    """Call ``target(n)`` for each n below ``count``, each on its own thread, and wait for all of them."""
    threads = [threading.Thread(target=target, args=(n,)) for n in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def silence_detail_workers(monkeypatch) -> None:
    """Stop the workers that read a row's details: focus and thumbnail, and the lengths on the Local tab."""
    for name in ("_kick_focus", "_kick_thumb", "_kick_prefetch"):
        monkeypatch.setattr(f"src.tui.screens.mixins.detail_focus.DetailFocusMixin.{name}", lambda *a: None)
    monkeypatch.setattr("src.tui.screens.main_screen.MainScreen._local_lengths_worker", lambda *a: None)


def silence_empty_feed_modal(monkeypatch) -> None:
    monkeypatch.setattr("src.tui.screens.main_screen.MainScreen._show_empty_feed_modal", lambda *a, **k: None)


DEMO_DIR = Path(__file__).resolve().parents[2] / "scripts" / "demo"


def demo_module(name: str):
    """A module of scripts/demo (the demo stage), imported the way the stage imports it: its folder on the path."""
    if str(DEMO_DIR) not in sys.path:
        sys.path.insert(0, str(DEMO_DIR))
    return importlib.import_module(name)


def goto_setting(screen, key: str):
    """Open the section of the setting ``key`` on the Settings page, with the cursor and the focus on its row."""
    items = screen.query_one("#settings-list")
    index, row = next((n, r) for n, r in enumerate(items.children) if r.has_class("settings-row") and r.fld.key == key)
    screen._show_section(row.fld.section)
    items.index = index
    items.focus()
    return row
