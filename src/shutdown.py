"""Ending the app from outside it: signals, and a terminal that has gone away."""

from __future__ import annotations

import os
import select
import sys
import threading
import time
from collections.abc import Callable

from src.tuning import GRACE_S, WATCH_S


def hung_up(fd: int) -> bool:
    """Whether the terminal behind ``fd`` is gone."""
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    return any(events & (select.POLLHUP | select.POLLERR) for _, events in poller.poll(0))


class ExitRequest:
    """The first request quits the app normally and forces the process out if that takes more than ``GRACE_S``.

    Later requests are ignored: one raised into a shutdown in progress leaves Textual's input thread running.
    """

    def __init__(self, quit_app: Callable[[], object], cleanup: Callable[[], None]) -> None:
        self._quit_app = quit_app
        self._cleanup = cleanup
        self._loop = None
        self.code: int | None = None

    def attach(self, loop) -> None:
        """The app is running on ``loop``: quit through it from now on and watch the terminal."""
        self._loop = loop
        if sys.platform != "win32" and sys.__stdin__ and sys.__stdin__.isatty():
            threading.Thread(target=self._watch, args=(sys.__stdin__.fileno(),), daemon=True).start()

    def request(self, code: int) -> None:
        if self.code is not None:
            return
        self.code = code
        if self._loop is None or self._loop.is_closed():
            self._cleanup()
            sys.exit(code)
        timer = threading.Timer(GRACE_S, self._force)
        timer.daemon = True
        timer.start()
        self._loop.call_soon_threadsafe(self._quit_app)

    def on_signal(self, signum: int, _frame) -> None:
        self.request(128 + signum)

    def _force(self) -> None:
        try:
            self._cleanup()
        finally:
            os._exit(self.code or 0)

    def _watch(self, fd: int) -> None:
        # A terminal can vanish without sending SIGHUP; Textual would then read end-of-file in a busy loop forever.
        while self.code is None:
            time.sleep(WATCH_S)
            try:
                gone = hung_up(fd)
            except OSError:
                gone = True
            if gone:
                self.request(129)  # what SIGHUP would have given
