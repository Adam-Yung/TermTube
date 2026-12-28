# src/tui/widgets/card_list.py

`CardListPanel`, the list panel of the Modern look. Holding, filtering, marking, removing and counting pages are `VideoListPanel`'s; this class overrides how a page is
cut (`_paginate`, `_cut`), drawn (`_put_rows`, `_render_rows`) and walked through (`step`, `turn`).

`step(dx, dy)` moves by one card, or returns the direction in which the page has to be turned. Before that it notes in `_landing` where the cursor comes in:
the same row or column on the other side, or the nearest card of a short page. `load_page` reads the note once.
The breadcrumb, the filter and the page number share one line above the cards; Classic's three lines would cost a row of pictures.
Tests: `src/tests/tui/test_modern_look.py`.
The card size setting gives the videos in a row; the panel's size gives the number of rows (`card_fit.py`).
