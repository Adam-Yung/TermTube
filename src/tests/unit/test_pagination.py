"""Pages cut to a height: they fill it exactly, entries stay near four rows, only the last page may be short."""

import pytest

from src.tui.pagination import IDEAL_ROWS, MIN_ROWS, entry_heights, paginate

HEIGHTS = range(1, 121)


@pytest.mark.parametrize("height", HEIGHTS)
def test_a_full_page_fills_the_height_with_heights_that_differ_by_one_at_most(height):
    heights = entry_heights(height)
    assert sum(heights) == height
    assert max(heights) - min(heights) <= 1
    assert min(heights) >= MIN_ROWS or len(heights) == 1


@pytest.mark.parametrize("height", HEIGHTS)
def test_the_count_is_the_one_whose_height_is_closest_to_the_ideal(height):
    count = len(entry_heights(height))
    allowed = [n for n in range(1, height + 1) if height / n >= MIN_ROWS] or [1]
    assert abs(height / count - IDEAL_ROWS) == min(abs(height / n - IDEAL_ROWS) for n in allowed)


@pytest.mark.parametrize("height,heights", [
    (0, (1,)), (2, (2,)), (5, (5,)), (6, (3, 3)), (18, (4, 4, 4, 3, 3)), (34, (4, 4, 4, 4, 4, 4, 4, 3, 3)),
])
def test_known_heights(height, heights):
    assert sorted(entry_heights(height), reverse=True) == list(heights)


def test_the_taller_entries_are_spread_over_the_page():
    heights = entry_heights(34)
    assert heights.index(3) >= 3 and abs(heights.index(3) - (len(heights) - 1 - heights[::-1].index(3))) >= 3


@pytest.mark.parametrize("height", [1, 7, 17, 34, 43])
@pytest.mark.parametrize("count", [0, 1, 7, 8, 9, 100])
def test_pages_hold_every_entry_once_and_only_the_last_is_short(height, count):
    pages = paginate(range(count), height)
    assert [i for p in pages for i in range(p.start, p.stop)] == list(range(count))
    full = entry_heights(height)
    assert all(p.heights == full for p in pages[:-1])
    assert all(p.heights == full[: len(p.heights)] for p in pages[-1:])
    assert all(p.headers == (None,) * len(p.heights) for p in pages)


def _rows(page):
    return sum(page.heights) + sum(header is not None for header in page.headers)


@pytest.mark.parametrize("run", [1, 2, 3, 7, 1000])
@pytest.mark.parametrize("height", [3, 5, 12, 17, 34, 43, 60])
def test_a_page_with_headers_still_fills_the_height(height, run):
    entries = list(range(200))
    pages = paginate(entries, height, lambda i: f"day {i // run}")
    assert [i for p in pages for i in range(p.start, p.stop)] == entries
    assert all(_rows(p) == height for p in pages[:-1]) and _rows(pages[-1]) <= height
    for page in pages:
        assert page.headers[0] == f"day {page.start // run}"  # the day is named again at the top of a page
        for i, header in enumerate(page.headers[1:], page.start + 1):
            assert header == (f"day {i // run}" if i % run == 0 else None)


def test_a_short_last_page_with_headers_is_not_stretched():
    full, last = paginate(range(11), 34, lambda i: "today")
    assert len(full.heights) == 8 and last.heights == full.heights[:3]


def test_a_height_too_small_for_a_header_and_two_lines_drops_the_headers():
    assert paginate(range(3), 2, lambda i: "today")[0].headers == (None,)


def test_growing_the_list_only_changes_the_last_page():
    day = "ab".__getitem__
    for grouped in (None, lambda i: day(i > 12)):
        before, after = paginate(range(20), 17, grouped), paginate(range(60), 17, grouped)
        assert after[: len(before) - 1] == before[:-1]
        kept = len(before[-1].heights)
        assert after[len(before) - 1].heights[:kept] == before[-1].heights
