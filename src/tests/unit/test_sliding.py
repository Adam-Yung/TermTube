"""The rows of a list without pages: they fill the height, slide to both ends, and a screenful skips nothing."""

import pytest

from src.tui.sliding import first_row, frame_for, thumb

HEIGHTS = range(1, 121)
COUNTS = (1, 2, 7, 16, 17, 40, 120)


@pytest.mark.parametrize("height", HEIGHTS)
def test_the_rows_add_up_to_the_height(height):
    frame = frame_for(height)
    for selected in range(frame.size):
        assert sum(frame.height(place, selected) for place in range(frame.size)) == height
    assert 0 <= frame.slot < frame.size
    assert frame.height(0, 1) == 2 or height < 4


def test_the_selected_row_has_the_height_of_one_on_a_page():
    assert {frame_for(height).selected for height in range(10, 121)} == {4, 5}


@pytest.mark.parametrize("height", HEIGHTS)
@pytest.mark.parametrize("count", COUNTS)
def test_every_position_is_on_screen_with_no_blank_row_at_the_ends(height, count):
    frame = frame_for(height)
    firsts = [frame.first(at, frame.slot, count) for at in range(count)]
    for at, first in enumerate(firsts):
        assert first <= at < first + frame.size
        assert first == 0 or first + frame.size <= count
    assert firsts[0] == 0 and firsts[-1] == max(0, count - frame.size)
    assert {after - before for before, after in zip(firsts, firsts[1:], strict=False)} <= {0, 1}


@pytest.mark.parametrize("height", HEIGHTS)
@pytest.mark.parametrize("count", COUNTS)
def test_a_step_never_moves_the_list_by_more_than_two_rows_from_any_place(height, count):
    """From wherever a click left the cursor, it ends up at the steady place within a screenful of steps."""
    frame = frame_for(height)
    for place in range(min(frame.size, count)):
        at, first = place, 0
        for _ in range(frame.size):
            if at == count - 1:
                break
            at, was = at + 1, first
            first = frame.first(at, frame.toward_slot(at - 1 - first), count)
            assert 0 <= first - was <= 2
        else:
            assert at - first == frame.slot or first in (0, count - frame.size)


@pytest.mark.parametrize("height", [3, 4, 9, 17, 33, 43])
@pytest.mark.parametrize("size,count", [(5, 6), (16, 17), (16, 600), (21, 100), (1, 600)])
def test_the_thumb_touches_an_end_only_when_the_list_does(height, size, count):
    for first in range(count - size + 1):
        start, length = thumb(first, size, count, height)
        assert length >= 1 and 0 <= start and start + length <= height
        assert (start == 0) == (first == 0)
        assert (start + length == height) == (first == count - size)


def test_no_thumb_when_everything_is_on_screen():
    assert thumb(0, 7, 7, 33) == thumb(0, 0, 0, 33) == (0, 0)


@pytest.mark.parametrize("shown,allowed", [(1, {0}), (2, {0}), (3, {1}), (4, {1, 2}), (5, {1, 2, 3})])
def test_a_walk_down_and_up_the_grid_keeps_the_selection_off_the_outer_rows(shown, allowed):
    count, first = 20, 0
    for row in [*range(count), *reversed(range(count))]:
        first = first_row(row, first, shown, count)
        assert 0 <= first <= count - shown and first <= row < first + shown
        if 0 < first < count - shown:
            assert row - first in allowed


def test_the_grid_does_not_move_while_the_selection_is_inside_its_rows():
    assert first_row(3, 1, 4, 20) == 1 and first_row(2, 1, 4, 20) == 1
    assert first_row(4, 1, 4, 20) == 2 and first_row(1, 1, 4, 20) == 0


def test_a_list_shorter_than_the_grid_starts_at_its_top():
    assert first_row(1, 0, 4, 2) == 0
