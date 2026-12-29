# src/tui/widgets/card_picture.py

One picture on a card with its labels (mark and day at the top left, length at the lower right), as its own widget so that only a change of the picture repaints it.

A sixel has two hazards. Text written later erases it, so it goes out with the last line of the picture and the labels are written again on top. It also
covers whatever was there, so none is written while a dialog is on top or a notice overlaps the picture; the picture is painted whole when the notice
has gone. Neither concerns half blocks or kitty placeholders, which are ordinary cells.
Tests: `src/tests/tui/test_card_pictures_live.py`.

A cut-off picture is clipped by the compositor, which cells allow and a sixel does not: its sixel holds `sixel_rows` rows and is written
only when exactly those are being drawn.
