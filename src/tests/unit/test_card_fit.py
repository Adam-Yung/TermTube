"""The grid of the Modern look fills any box exactly, and pages are slices of the grid's size."""

import pytest

from src.tui.card_fit import CAPTION, MAX_WIDTH, MIN_PICTURE, MIN_WIDTH, SHORT_CAPTION, cut_pages, fit_cards

BOXES = [(w, h) for w in (40, 61, 76, 80, 96, 100, 120, 137, 156, 180, 240) for h in (8, 11, 15, 19, 27, 35, 53)]


@pytest.mark.parametrize("tiles", [False, True])
@pytest.mark.parametrize("box", BOXES)
def test_the_cards_fill_the_box_and_differ_by_a_cell_at_most(box, tiles):
    fit = fit_cards(*box, tiles)
    assert (fit.xs[0], fit.ys[0], fit.xs[-1], fit.ys[-1]) == (0, 0, *box)
    assert fit.capacity == fit.cols * fit.rows > 0
    for edges in (fit.xs, fit.ys):
        sizes = {b - a for a, b in zip(edges, edges[1:], strict=False)}
        assert max(sizes) - min(sizes) <= 1


@pytest.mark.parametrize("box", BOXES)
def test_a_card_has_room_for_its_picture_and_its_words(box):
    fit = fit_cards(*box)
    assert fit.caption in (CAPTION, SHORT_CAPTION)
    for index in range(fit.capacity):
        _, _, width, height = fit.cell(index)
        cols, rows = fit.picture(index)
        assert MIN_WIDTH <= width <= MAX_WIDTH + 1
        assert cols == width - 2 and rows >= MIN_PICTURE and rows + fit.caption <= height


@pytest.mark.parametrize(("box", "grid"), [((80, 15), (3, 2)), ((120, 27), (5, 3)), ((180, 35), (6, 3))])
def test_the_grid_of_the_usual_terminals(box, grid):
    fit = fit_cards(*box)
    assert (fit.cols, fit.rows) == grid


@pytest.mark.parametrize(("box", "window", "compact", "comfortable"), [
    ((80, 14), 80, (3, 2), (3, 2)),  # no room: two videos would be all
    ((120, 26), 120, (5, 3), (3, 2)),
    ((120, 45), 160, (4, 4), (3, 3)),
    ((152, 61), 197, (5, 6), (4, 5)),
])
def test_comfortable_cards_are_fewer_where_there_is_room(box, window, compact, comfortable):
    grids = [fit_cards(*box), fit_cards(*box, comfy_window=window)]
    assert [(fit.cols, fit.rows) for fit in grids] == [compact, comfortable]


@pytest.mark.parametrize("box", [(1, 1), (3, 40), (200, 2), (0, 0)])
def test_a_tiny_box_still_holds_one_card(box):
    fit = fit_cards(*box)
    cols, rows = fit.picture(0)
    assert fit.capacity >= 1 and cols >= 1 and rows >= 1


@pytest.mark.parametrize("box", BOXES[::5])
def test_a_click_finds_the_card_it_is_on(box):
    fit = fit_cards(*box)
    for index in range(fit.capacity):
        x, y, width, height = fit.cell(index)
        assert fit.index_at(x, y) == fit.index_at(x + width - 1, y + height - 1) == index


def test_pages_are_slices_of_the_grid():
    pages = cut_pages(list(range(20)), 8)
    assert [(p.start, p.stop) for p in pages] == [(0, 8), (8, 16), (16, 20)]
    assert cut_pages([], 8) == []


def test_a_day_is_named_on_its_first_card_and_on_each_page():
    days = ["mon"] * 3 + ["tue"] * 3
    pages = cut_pages(days, 4, group_by=str)
    assert [p.headers for p in pages] == [("mon", None, None, "tue"), ("tue", None)]
