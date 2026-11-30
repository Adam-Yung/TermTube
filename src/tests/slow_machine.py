"""Pytest plugin that makes timing-dependent TUI tests fail on any machine.

    PAUSE_SCALE=0.1 .venv/bin/python -m pytest -p src.tests.slow_machine -n 3 src/tests/tui

Every ``Pilot.pause(delay)`` lasts a tenth as long, which is what a ten times slower runner looks like to a test.
A test that fails only this way sleeps where it should wait for a state (``src/tests/tui/waits.until``).
"""

import os

from textual.pilot import Pilot

_real_pause = Pilot.pause
_SCALE = float(os.environ.get("PAUSE_SCALE", "0.1"))


async def _scaled_pause(self, delay=None):
    return await _real_pause(self, None if delay is None else delay * _SCALE)


Pilot.pause = _scaled_pause
