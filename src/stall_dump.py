"""With --debug, a frozen UI writes every thread's stack to a file beside the app log."""

from __future__ import annotations

import faulthandler
from typing import TextIO

from src import logger
from src.tuning import STALL_AFTER_S


def open_dump_file() -> TextIO | None:
    """``<log>-stall.log``, or None unless --debug is on and the file can be made."""
    log = logger.log_file() if logger.is_debug() else None
    if not log:
        return None
    try:
        return log.with_name(f"{log.stem}-stall.log").open("w", encoding="utf-8")
    except OSError:
        return None


def arm(file: TextIO, after: float = STALL_AFTER_S) -> None:
    """(Re)start the countdown: the stacks are written only if nothing re-arms it within ``after`` seconds."""
    faulthandler.dump_traceback_later(after, file=file)


def disarm(file: TextIO) -> None:
    faulthandler.cancel_dump_traceback_later()
    file.close()
