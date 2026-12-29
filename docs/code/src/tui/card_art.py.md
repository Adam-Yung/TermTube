# src/tui/card_art.py

Turns a picture file into what the terminal shows on a card. Runs in a worker thread; an `Art` is finished data that the UI thread only copies out.

- Half blocks: two pixels per cell. Works everywhere with 24-bit colour, and in tmux.
- kitty: the picture is sent once, under an id, and the cells hold placeholder characters that name the id, row and column. Text drawn over a cell
  replaces that part of the picture, and nothing is sent again when the page is redrawn. The id is freed with `kitty_delete`.
  Inside tmux each kitty message goes in the passthrough envelope, or tmux swallows it and the card stays blank (real images reach tmux only with `MYYOUTUBE_IMAGES=1`).
- Sixel: the escape sequence is part of the last line of cells and is written after them, because text erases a sixel.

`textual-image`, which the detail panel uses, is not used here: it encodes in the UI thread while drawing, and once per widget and redraw. Two dozen
pictures would freeze the screen for a second at each page. Its private `get_cell_size` is read for the size of a cell; if that ever goes away
the module takes 10 by 20 pixels, which scales the picture but does not break it. `_MARKS` is kitty's published table of row and column marks.

A picture is cropped to the card; `whole` letterboxes it, for a channel's square avatar. Decision: `docs/decisions/thumbnails.md` (2026-12-26).
Tests: `src/tests/unit/test_card_art.py`.

`_fitted` takes the 16:9 middle of a file and stretches it to the cells, which `card_fit` keeps within half a row of 16:9. Cropping to
the cells instead cut the title text off thumbnails; a 4:3 file loses its black bars this way.
