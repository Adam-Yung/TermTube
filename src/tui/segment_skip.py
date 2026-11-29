"""SponsorBlock auto-skip for a playing track, shared by the audio and video players."""

from __future__ import annotations

from src.sponsorblock import Segment

POLL_INTERVAL_S = 1.0
"""How often the players ask mpv for its position."""
_MIN_EARLY_POLL_S = 0.1
_PAST_START_S = 0.05


class SegmentSkipper:
    """Segments sorted by start, each offered once as playback reaches it; the pointer only moves forward."""

    def __init__(self, segments: list[Segment] | None = None) -> None:
        self.segments: list[Segment] = [] if segments is None else segments
        self._next = 0

    def take(self, pos: float) -> Segment | None:
        """The segment containing ``pos`` that has not been skipped yet, or None."""
        segments = self.segments
        while self._next < len(segments) and segments[self._next].end <= pos:
            self._next += 1
        if self._next >= len(segments):
            return None
        segment = segments[self._next]
        if not segment.start <= pos < segment.end:
            return None
        self._next += 1
        return segment

    def early_poll_s(self, pos: float, *, paused: bool) -> float | None:
        """Seconds until an extra poll, when the next segment starts before the regular one; call after ``take``."""
        if paused or self._next >= len(self.segments):
            return None
        ahead = self.segments[self._next].start - pos
        if not 0 < ahead < POLL_INTERVAL_S:
            return None
        return max(_MIN_EARLY_POLL_S, ahead + _PAST_START_S)
