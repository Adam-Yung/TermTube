# src/tui/card_fit.py

The arithmetic of the Modern look's grid, without a widget: how many cards fit a box of cells and where each one is.

`fit_cards(width, height, tiles, per_row, cell)` puts `per_row` cards beside each other (`PER_ROW`: the card size), fewer where one would
get under 22 cells. The picture's rows follow from its columns and the cell's shape (the terminal's own, for half blocks too: many fonts are not
exactly 1:2), so it is 16:9 to within half a row; rows of cards are
all that height and go on past the end of the box, which cuts off the last one. `rows` counts the whole ones: scrolling, screenfuls and
fetching ahead go by those. The title keeps its two lines unless one line gains a whole row. A box too low for one card gets a narrower,
centred picture, never a cut one. `tiles` is for pages of channels, playlists or folders only: their pictures say little, so the cards are
low, more of them, and fill the box exactly.

`CardFit` answers in cells: `cell(i)` the card, `art` the size of every picture, `picture_at(i)` where one starts, `index_at(x, y)` the card under the mouse.
`cut_pages` cuts the held entries into screenfuls, which only fetching ahead and the memory bound count in. Decision: `docs/decisions/ui.md`
(2026-12-26, 2026-12-28). Tests: `src/tests/unit/test_card_fit.py`.
