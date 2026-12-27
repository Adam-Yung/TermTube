"""Thumbnail display: textual-image (kitty/sixel) when usable, else PIL half-block ANSI."""

from __future__ import annotations

import os
from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.css.query import NoMatches
from textual.widget import Widget
from textual.widgets import Static

from src.plat import IS_WINDOWS
from src.strings import text

# textual_image probes the terminal at import, so src/main.py imports it before Textual starts its I/O threads.
# Pixel images are off inside tmux (passthrough flickers) unless MYYOUTUBE_IMAGES=1.
_IN_TMUX = bool(os.environ.get("TMUX")) and not IS_WINDOWS
_FORCE_IMAGES = os.environ.get("MYYOUTUBE_IMAGES") == "1"

_HAS_TEXTUAL_IMAGE = False
if not _IN_TMUX or _FORCE_IMAGES:
    try:
        from textual_image.renderable import Image as _AutoRenderable
        from textual_image.renderable.unicode import Image as _UnicodeRenderable
        from textual_image.widget import Image as _TIImage
        if _AutoRenderable is not _UnicodeRenderable:
            _HAS_TEXTUAL_IMAGE = True
        elif IS_WINDOWS and bool(os.environ.get("WT_SESSION")):
            _HAS_TEXTUAL_IMAGE = True
    except ImportError:
        pass


def pixel_images_enabled(config) -> bool:
    """True when thumbnails should be real images: the terminal can show them and the user did not pick ``symbols``."""
    return _HAS_TEXTUAL_IMAGE and config.thumbnail_format != "symbols"


def pixel_protocol() -> str:
    """``kitty`` or ``sixel``: how this terminal takes images; empty when it takes neither."""
    if not _HAS_TEXTUAL_IMAGE:
        return ""
    from textual_image.renderable import SixelImage, TGPImage

    return {SixelImage: "sixel", TGPImage: "kitty"}.get(_AutoRenderable, "")


class ThumbnailWidget(Widget):
    """Updates are keyed by id (`set_video_id`); a result for a stale id is dropped."""

    DEFAULT_CSS = """
    ThumbnailWidget {
        background: #050505;
        width: 100%;
        height: 100%;
        align: center middle;
    }

    #thumb-status {
        content-align: center middle;
        width: 100%;
        height: 100%;
        color: #444444;
    }

    #thumb-image {
        width: 100%;
        height: 100%;
        content-align: center middle;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._current_id: str = ""

    def compose(self) -> ComposeResult:
        yield Static(text("thumbnail.none"), id="thumb-status", markup=True)
        if _HAS_TEXTUAL_IMAGE:
            image = _TIImage(id="thumb-image")
            image.display = False
            yield image

    def _pixel(self) -> bool:
        """Pixel image mode for this moment; the Settings choice applies from the next thumbnail."""
        try:
            return pixel_images_enabled(self.app.config)
        except (RuntimeError, AttributeError):
            return _HAS_TEXTUAL_IMAGE

    def set_video_id(self, video_id: str) -> None:
        self._current_id = video_id

    def set_loading(self) -> None:
        self._show_status(text("thumbnail.loading"))

    def set_placeholder(self) -> None:
        self._show_status(text("thumbnail.none"))

    def set_image_path(self, video_id: str, path: Path) -> None:
        """Show an image file via textual-image; no-op without it."""
        if video_id != self._current_id:
            return
        if not (_HAS_TEXTUAL_IMAGE and self._pixel()):
            return
        try:
            img = self.query_one("#thumb-image")
            img.image = path
            img.display = True
            self.query_one("#thumb-status").display = False
        except Exception:
            self.set_placeholder()

    def set_ansi(self, video_id: str, ansi: str) -> None:
        """Show half-block ANSI art; no-op while pixel images are active."""
        if video_id != self._current_id:
            return
        if self._pixel():
            return
        self._hide_image()  # capable terminal, user chose symbols
        if ansi:
            try:
                self.query_one("#thumb-status", Static).update(Text.from_ansi(ansi))
                self.query_one("#thumb-status").display = True
            except Exception:
                self.set_placeholder()
        else:
            self.set_placeholder()

    def _show_status(self, markup: str) -> None:
        try:
            self.query_one("#thumb-status", Static).update(markup)
            self.query_one("#thumb-status").display = True
        except Exception:
            pass
        self._hide_image()

    def _hide_image(self) -> None:
        if _HAS_TEXTUAL_IMAGE:
            try:
                self.query_one("#thumb-image").display = False
            except NoMatches:
                pass
