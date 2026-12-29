"""The grid of the Modern look: 16:9 pictures across the box, rows down past its end, pages of its whole cards."""

import pytest

from src.tui.card_fit import CAPTION, MIN_WIDTH, PER_ROW, SHORT_CAPTION, cut_pages, fit_cards

BOXES = [(w, h) for w in (40, 61, 76, 80, 96, 100, 120, 137, 156, 180, 240) for h in (8, 11, 15, 19, 27, 35, 53)]


CELLS = [(1, 2), (9, 19), (8, 16), (14, 30), (10, 18)]


@pytest.mark.parametrize("box", BOXES)
def test_tiles_fill_the_box_and_differ_by_a_cell_at_most(box):
    fit = fit_cards(*box, True)
    assert (fit.xs[0], fit.ys[0], fit.xs[-1], fit.ys[-1]) == (0, 0, *box)
    assert fit.capacity == fit.drawn == fit.cols * fit.rows > 0
    for edges in (fit.xs, fit.ys):
        sizes = {b - a for a, b in zip(edges, edges[1:], strict=False)}
        assert max(sizes) - min(sizes) <= 1


@pytest.mark.parametrize("cell", CELLS)
@pytest.mark.parametrize("box", BOXES)
def test_every_picture_is_16_by_9_to_within_half_a_row_and_a_row_of_cards_is_whole(box, cell):
    width, height = box
    fit = fit_cards(*box, cell=cell)
    cols, rows = fit.picture(0)
    assert abs(rows - cols * cell[0] / cell[1] * 9 / 16) <= (0.5 if rows + fit.caption < height else 1)
    assert fit.caption in (CAPTION, SHORT_CAPTION) and rows >= 1
    assert fit.xs[-1] == width and fit.ys[fit.rows] <= max(height, rows + fit.caption)
    assert fit.ys[-1] >= height or fit.rows == 1, "the cards go on to the end of the box"
    assert fit.drawn - fit.capacity in (0, fit.cols), "one row at most is cut off"
    for index in range(fit.drawn):
        x, _, card, tall = fit.cell(index)
        left, _ = fit.picture_at(index)
        assert card >= MIN_WIDTH and tall == rows + fit.caption
        assert x < left and left + cols < x + card


def test_a_low_box_narrows_the_picture_rather_than_cut_it():
    fit = fit_cards(186, 12)
    cols, rows = fit.picture(0)
    assert (fit.rows, rows + fit.caption) == (1, 12) and cols < fit.cell(0)[2] - 2
    assert fit.picture_at(0)[0] > 1, "centred"


def test_the_two_line_title_gives_way_only_where_that_gains_a_row():
    assert fit_cards(120, 30, per_row=4).caption == SHORT_CAPTION
    assert fit_cards(120, 33, per_row=4).caption == CAPTION


@pytest.mark.parametrize(("box", "comfortable", "compact"), [
    ((60, 20), 2, 2),  # too narrow for three
    ((80, 15), 3, 3),
    ((120, 27), 3, 4),
    ((186, 63), 3, 4),  # a maximised window with the side column
    ((400, 90), 3, 4),
])
def test_the_card_size_sets_the_videos_in_a_row(box, comfortable, compact):
    assert fit_cards(*box, per_row=PER_ROW["comfortable"]).cols == comfortable
    assert fit_cards(*box, per_row=PER_ROW["compact"]).cols == compact


@pytest.mark.parametrize("box", [(1, 1), (3, 40), (200, 2), (0, 0)])
def test_a_tiny_box_still_holds_one_card(box):
    fit = fit_cards(*box)
    cols, rows = fit.picture(0)
    assert fit.capacity >= 1 and cols >= 1 and rows >= 1


@pytest.mark.parametrize("box", BOXES[::5])
def test_a_click_finds_the_card_it_is_on(box):
    fit = fit_cards(*box)
    for index in range(fit.drawn):
        x, y, width, height = fit.cell(index)
        assert fit.index_at(x, y) == fit.index_at(x + width - 1, y + height - 1) == index


def test_pages_are_slices_of_the_grid():
    pages = cut_pages(list(range(20)), 8)
    assert [(p.start, p.stop) for p in pages] == [(0, 8), (8, 16), (16, 20)]
    assert cut_pages([], 8) == []
