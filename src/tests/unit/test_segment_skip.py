"""When to poll again so a slow poll interval does not make SponsorBlock skips late."""

from src.sponsorblock import Segment
from src.tui.segment_skip import POLL_INTERVAL_S, SegmentSkipper


def _skipper():
    return SegmentSkipper([Segment(start=10.4, end=20.0, category="sponsor")])


def test_playback_is_polled_once_a_second():
    assert POLL_INTERVAL_S == 1.0


def test_a_segment_starting_before_the_next_poll_asks_for_an_early_one():
    assert 0.4 <= _skipper().early_poll_s(10.0, paused=False) <= 0.5


def test_no_early_poll_when_paused_far_away_or_already_skipped():
    assert _skipper().early_poll_s(10.0, paused=True) is None
    assert _skipper().early_poll_s(5.0, paused=False) is None
    skipper = _skipper()
    assert skipper.take(10.5)
    assert skipper.early_poll_s(10.0, paused=False) is None
