"""Tell the viewer when the processor, not the graphics card, is decoding the video."""

from __future__ import annotations

import threading

from src import logger, player
from src.plat import IS_LINUX
from src.strings import text

# mpv has no decoder to report until the first frames, and never has one for a file without video.
_ATTEMPTS = 5
# Cover art of an audio file: one still picture, which costs the processor nothing.
_STILL_PICTURES = {"mjpeg", "png", "gif", "bmp"}


class DecodingCheck:
    """Looks once, early in playback, at how mpv decodes."""

    def __init__(self) -> None:
        self._left = _ATTEMPTS
        self._lock = threading.Lock()  # a slow poll overlaps the next one: Textual cannot stop its thread

    def software_codec(self, socket_path: str) -> str | None:
        """The codec, the first time mpv reports that it decodes the video in software; otherwise None."""
        with self._lock:
            return self._look(socket_path)

    def _look(self, socket_path: str) -> str | None:
        if not self._left:
            return None
        self._left -= 1
        hwdec, codec = player.video_decoding(socket_path=socket_path)
        if hwdec is None or codec is None:
            return None
        self._left = 0
        logger.debug("video decoding: codec=%s hwdec=%s", codec, hwdec)
        return codec if hwdec == "no" and codec not in _STILL_PICTURES else None


def software_notice(codec: str, *, prefer_av1: bool) -> str:
    if codec == "av1" and prefer_av1:
        return text("watch_modal.software_av1", codec=codec)
    return text("watch_modal.software_linux" if IS_LINUX else "watch_modal.software", codec=codec)
