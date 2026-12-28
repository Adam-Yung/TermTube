# src/tui/card_fit.py

The arithmetic of the Modern look's page, without a widget: how many cards fit a box of cells, where each one is, and which videos are on which page.

`fit_cards(width, height, tiles, per_row)` puts `per_row` cards beside each other (`PER_ROW`: the card size), fewer where one would get under
22 cells, and takes the number of rows whose pictures come out nearest to 16:9. The leftover cells are spread over the cards, one each, so the grid ends exactly at the edges.
Pictures in one row of cards have the same height; the spare line goes to the caption. `tiles` is for pages of channels, playlists or folders only:
their pictures say little, so the cards are low and there are more of them.

`CardFit` answers in cells: `cell(i)` the card, `picture(i)` the size of its picture, `index_at(x, y)` the card under the mouse.
`cut_pages` slices the held entries by the capacity. A day of the History takes no line of its own, unlike in Classic; it is a label on the first
card of that day and on the first card of each page. Decision: `docs/decisions/ui.md` (2026-12-26). Tests: `src/tests/unit/test_card_fit.py`.
