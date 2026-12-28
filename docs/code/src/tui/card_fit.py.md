# src/tui/card_fit.py

The arithmetic of the Modern look's grid, without a widget: how many cards fit a box of cells and where each one is.

`fit_cards(width, height, tiles, per_row)` puts `per_row` cards beside each other (`PER_ROW`: the card size), fewer where one would get under
22 cells, and takes the number of rows whose pictures come out nearest to 16:9. The leftover cells are spread over the cards, one each, so the grid ends exactly at the edges.
Every picture has the height of the lowest card's, so that a move of the grid by a row keeps its size and it is not made again; a spare line stays blank. `tiles` is for pages of channels, playlists or folders only:
their pictures say little, so the cards are low and there are more of them.

`CardFit` answers in cells: `cell(i)` the card, `picture(i)` the size of its picture, `index_at(x, y)` the card under the mouse.
`cut_pages` cuts the held entries into screenfuls, which only fetching ahead and the memory bound count in. Decision: `docs/decisions/ui.md`
(2026-12-26, 2026-12-28). Tests: `src/tests/unit/test_card_fit.py`.
