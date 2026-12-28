"""The grid of the Modern look fills any box exactly, and pages are slices of the grid's size."""

import pytest

from src.tui.card_fit import CAPTION, MIN_PICTURE, MIN_WIDTH, PER_ROW, SHORT_CAPTION, cut_pages, fit_cards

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
        assert MIN_WIDTH <= width
        assert cols == width - 2 and rows >= MIN_PICTURE and rows + fit.caption <= height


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
    for index in range(fit.capacity):
        x, y, width, height = fit.cell(index)
        assert fit.index_at(x, y) == fit.index_at(x + width - 1, y + height - 1) == index


def test_pages_are_slices_of_the_grid():
    pages = cut_pages(list(range(20)), 8)
    assert [(p.start, p.stop) for p in pages] == [(0, 8), (8, 16), (16, 20)]
    assert cut_pages([], 8) == []


def test_every_picture_has_one_height_though_the_rows_of_cards_differ():
    fit = fit_cards(120, 37, per_row=PER_ROW["compact"])
    assert len({fit.cell(index)[3] for index in range(fit.capacity)}) > 1
    assert len({fit.picture(index)[1] for index in range(fit.capacity)}) == 1
