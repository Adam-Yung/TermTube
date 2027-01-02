# src/tui/card_pictures.py

Which card pictures to load, in what order, and which to keep.

`want(jobs)` is called on every page: this page's pictures first, then the next page's. It replaces what was waiting, so a page that was left costs at
most the pictures already begun. Pictures on disk are made at once. The rest wait `FETCH_DWELL_S`, so paging through a list asks nobody for anything.
`LANES` worker threads share one `PictureQueue`; they only take jobs and never look at a widget. A result for a size, page or look that is gone is freed.

Finished pictures are kept for about three pages and their neighbours, so going back is instant. A picture that could not be had is remembered as
missing until the list is loaded anew or its row gets another address.

kitty images live in the terminal's memory. They are deleted when a picture is dropped and when the panel goes away, which includes quitting.
Tests: `src/tests/unit/test_card_pictures.py`, `src/tests/tui/test_card_pictures_live.py`.

`protocol_now` tells the panel which cut-off cards need a sixel of their own.

An unchanged ordered set of jobs keeps its dwell and queue. A move inside the grid would otherwise probe two screens of files
and postpone the first missing pictures. Disk reads can outlast the dwell. The queue reserves the id for one lane until
the UI accepts its result, so the UI can discard a duplicate waiting for that same size. A failed attempt with an old address
leaves the new address for the lane to take next.

Reviewed: fe7870cb Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
