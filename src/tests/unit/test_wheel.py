"""The wheel moves a row for every few events, and always for the first one."""

import pytest

from src.config import Config
from src.tui import wheel


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(wheel, "monotonic", lambda: now[0])
    return now


@pytest.mark.parametrize(("speed", "rows"), [("slow", 2), ("normal", 4), ("fast", 12)])
def test_a_flick_moves_one_row_for_every_few_events(clock, speed, rows):
    steps = wheel.WheelSteps()
    assert sum(steps.moves(1, wheel.EVENTS_PER_ROW[speed]) for _ in range(12)) == rows


def test_the_first_event_after_a_pause_or_a_turn_moves(clock):
    steps = wheel.WheelSteps()
    assert [steps.moves(1, 3), steps.moves(1, 3), steps.moves(-1, 3), steps.moves(-1, 3)] == [True, False, True, False]
    clock[0] += 1
    assert steps.moves(-1, 3)


@pytest.mark.parametrize(("value", "speed"), [("slow", "slow"), ("fast", "fast"), ("warp", "normal"), (None, "normal")])
def test_an_unknown_scroll_speed_reads_as_normal(tmp_path, value, speed):
    config = Config(path=str(tmp_path / "config.yaml"))
    config.set("scroll_speed", value)
    assert config.scroll_speed == speed
