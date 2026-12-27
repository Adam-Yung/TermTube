# src/tui/card_fit.py

The arithmetic of the Modern look's page, without a widget: how many cards fit a box of cells, where each one is, and which videos are on which page.

`fit_cards(width, height, tiles)` tries every number of columns and rows and takes the grid whose pictures come out nearest to 16:9 with cards of a
comfortable width (22 cells the least). Compact cards aim at 30 cells. Comfortable ones (`comfy_window`, the window's width) aim at a fifth of the window's, between 40 and
48, and the wider the aim the more it weighs against fitting in another card. Where that grid would hold fewer than six videos the
compact one is used. The window's width, not the box's, is used because a side column must not shrink the aim. The leftover cells are spread over the cards, one each, so the grid ends exactly at the edges.
Pictures in one row of cards have the same height; the spare line goes to the caption. `tiles` is for pages of channels, playlists or folders only:
their pictures say little, so the cards are low and there are more of them.

`CardFit` answers in cells: `cell(i)` the card, `picture(i)` the size of its picture, `index_at(x, y)` the card under the mouse.
`cut_pages` slices the held entries by the capacity. A day of the History takes no line of its own, unlike in Classic; it is a label on the first
card of that day and on the first card of each page. Decision: `docs/decisions/ui.md` (2026-12-26). Tests: `src/tests/unit/test_card_fit.py`.
