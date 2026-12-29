"""How far the wheel or a trackpad moves: whole rows, one for every few events."""

from __future__ import annotations

from time import monotonic

EVENTS_PER_ROW = {"slow": 6, "normal": 3, "fast": 1}
LINES_PER_EVENT = {"slow": 1, "normal": 2, "fast": 4}
"""What a scrolling box or page moves per event, where lines and not rows are counted."""
_PAUSE_S = 0.3


class WheelSteps:
    """Counts the events of one direction; the first after a pause or a turn acts at once, so a single notch moves."""

    def __init__(self) -> None:
        self._direction = 0
        self._last = 0.0
        self._count = 0

    def moves(self, direction: int, per_row: int) -> bool:
        """True when this event moves a row."""
        now = monotonic()
        fresh = direction != self._direction or now - self._last > _PAUSE_S
        self._direction, self._last = direction, now
        self._count = 0 if fresh else (self._count + 1) % per_row
        return self._count == 0
