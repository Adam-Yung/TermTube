# src/tui/widgets/list_pages.py

The data half of `VideoListPanel`: one flat list of entries and the pages cut from it for the current height. `video_list.py.md` describes what is on screen.

- **Pages are positions.** `_pages` and `_filtered_pages` map a page number to a `Page` (start, heights, headers); the entries live only in `_entries` and `_filtered`. Cutting again for another height therefore loses nothing.
- **Height without layout.** `_list_height` is the panel's height minus the breadcrumb, the indicator and an open filter bar. Reading it off the list would be one layout late, and the page would be drawn twice. The three bars must stay one row each in `theme.tcss`; `test_page_fit.py` compares the result with the real list. Before the first layout the panel has no height and the screen's stands in, less the main screen's header, tabs and footer.
- **Dedup by id.** `_seen_ids` drops an entry already held. Entries without an id are never dropped as duplicates.
- **Memory bound.** Over 600 entries, whole pages are dropped from the start, never the page in view nor the two before it, unless the caller passes `evict=False` (local lists, which cannot refetch). Nothing ahead of the cursor is dropped, so a feed read ahead can exceed the bound. `_dropped` keeps the numbers of the pages left, so `first_page` can be above 1. While a filter is on, the page of the entry under the cursor before it (`_anchor`) counts as the one in view.
- **Home stash.** `_visited` is the end of the furthest page opened, as a position: resizing neither marks rows as seen nor unseen, apart from rows a taller page brings on screen.
- `entries_left` counts the page on screen too. It decides when to fetch ahead, instead of a page number, which would depend on the height of the window.

`held_state` and `adopt` hand the rows, marks, filter, notes and selected video to the panel of another look (`tui/looks.py`). `_HELD` lists the fields that go along: add a new field there when it says what the panel holds, not how it draws it.

`_cut` is the one place that turns entries into pages; Modern (`card_list.py`) and the list without pages (`pageless_list.py`) override it. `_index_of`
finds an entry by id, or by identity when it has none.

Reviewed: 1804aa51 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
