# src/tui/sliding.py

The arithmetic of the lists without pages (`widgets/pageless_list.py`, the Modern grid), free of Textual like `pagination.py`, so it is tested on every height
(`src/tests/unit/test_sliding.py`).

- **A frame fills the height exactly.** Every row has two lines and the selected one 4, or 5 when the height is odd: the list then never needs a
  part of a row or a blank line. Under 10 lines the selected row has only 2 or 3, so that a neighbour still fits.
- **Row heights belong to places, not to videos.** While the cursor rests at the steady place (`slot`, about two fifths down), a step changes only
  which video each row shows, and no row changes size.
- `first` keeps the window inside the list, which is what makes the cursor leave the steady place at both ends.
- `toward_slot` brings the cursor back after a click or after more rows arrived: one row per step, so the list never moves by more than two.
- `thumb` keeps one line free at an end the list has not reached. Otherwise the rail of a long list would claim the end several rows early.
- `first_row` is the grid's: the outer rows are a margin from three rows on. With two there is no middle, and the owner chose the top row,
  so that the row below always shows what comes next.
