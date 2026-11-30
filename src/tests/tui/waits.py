"""Waiting for the app under test, shared by the headless TUI modules."""

import time

from textual.css.query import NoMatches
from textual.worker import WorkerCancelled

_TIMEOUT_S = 20


async def settle(app, pilot):
    """Let the workers finish and the screen redraw; a superseded worker is not a failure."""
    for _ in range(3):
        try:
            await app.workers.wait_for_complete()
        except WorkerCancelled:
            pass
        await pilot.pause()


async def until(pilot, check):
    """Wait for a state, never for a fixed time that a slow machine overruns. A row not there yet is not an error."""
    deadline = time.monotonic() + _TIMEOUT_S
    while True:
        try:
            if check():
                return
        except (KeyError, IndexError, TypeError, NoMatches):
            pass
        assert time.monotonic() < deadline, "condition never became true"
        await pilot.pause(0.02)
