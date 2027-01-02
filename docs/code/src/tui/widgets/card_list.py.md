# src/tui/widgets/card_list.py

`CardListPanel`, the list panel of the Modern look, is a `SlidingList` (see its mirror) whose window is whole rows of cards.

- `_first` is always a multiple of the columns. `_place_for` moves the window only when the selected row would be an outer one (`first_row`,
  `src/tui/sliding.py`); `turn_page` and a click keep the card's place on screen instead.
- `_put` only moves the cursor when every card stays where it is, so no picture is redrawn or sent again.
- The end is the last row, not the last video: reaching it asks for more, once.
The breadcrumb, the filter and the position share one line above the cards; Classic's three lines would cost a row of pictures.
Tests: `src/tests/tui/test_modern_navigation.py`, `src/tests/tui/test_modern_look.py`.
The card size setting gives the videos in a row; the panel's size gives the number of rows (`card_fit.py`).
The wheel moves a row (`roll`), a screenful moves by the grid's rows (`turn_page`); both keep the card's place (`_shift`).
The last cards on screen may be cut off. `shown_entries` leaves them out, `pick` scrolls one in, and a sixel key carries the rows that
show (`Key.cut`), taken from the panel's height since the grid may not be laid out yet.
Known cost, sixel only: a row that scrolls in from the cut-off place is encoded a second time, whole, and shows the empty box until then.

Emptying the grid withdraws its picture requests even if no next grid arrives. A grid binds its pictures by position in one pass.
A single result arriving later looks up every visible occurrence of its video.
