# src/tui/widgets/card_grid.py

Draws one screenful of cards and takes the keys and the mouse. It has the id `list-view` and the focus, like the list it stands in for, so the screens find it.

The grid draws text and the selection by itself, line by line; each picture is a `CardPicture` child laid over it. Moving the cursor repaints the edges
and the caption of two cards and no picture, which is what keeps it fast and keeps images from being sent again.

The selection is a bar on both sides of the picture and a bright title: the picture itself is never tinted. `keymap.CARDS` holds the keys that differ
from Classic; they are bound here and not on the screen, so they only count while the cards have the focus. `step` says when a move goes
left of the first card, and `w`/`W` are the screen's own page actions, so fetching more, the side list and the hints behave as in Classic.
Tests: `src/tests/tui/test_modern_navigation.py`, `src/tests/tui/test_modern_look.py`.
The pictures of a cut-off row reach past the grid's end; the compositor clips them.

Reviewed: 053cdc36 comment_lines and the card pictures behave as described; only names changed
