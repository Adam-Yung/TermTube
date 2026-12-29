# src/tui/card_pictures.py

Which card pictures to load, in what order, and which to keep.

`want(jobs)` is called on every page: this page's pictures first, then the next page's. It replaces what was waiting, so a page that was left costs at
most the pictures already begun. Pictures on disk are made at once. The rest wait `FETCH_DWELL_S`, so paging through a list asks nobody for anything.
`LANES` worker threads share one `PictureQueue`; they only take jobs and never look at a widget. A result for a size, page or look that is gone is freed.

Finished pictures are kept for about three pages and their neighbours, so going back is instant. A picture that could not be had is remembered as
missing until the list is loaded anew or its row gets another address.

kitty images live in the terminal's memory. They are deleted when a picture is dropped and when the panel goes away, which includes quitting.
Tests: `src/tests/unit/test_card_pictures.py`, `src/tests/tui/test_card_pictures_live.py`.

`protocol_now` is also what the panel lays the grid out for: the cell's shape for real images, 1:2 for half blocks.
