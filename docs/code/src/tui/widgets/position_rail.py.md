# src/tui/widgets/position_rail.py

The one-cell line at the right edge of the list without pages. It stands in the place of the list's border, which `theme.tcss` drops under
`-look-pageless`, so it costs no width. The bright part shows which of the loaded videos are on screen; it disappears when all are. A click posts
`Jumped` with the part of the way down, and `PagelessList` moves the cursor there. `top` skips the breadcrumb line, so the rail stands beside the
rows. The accent comes from `color` in `theme.tcss`, one rule per theme.
