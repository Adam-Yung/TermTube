# src/tui/widgets/list_filter.py

`FilterBar` and the filtering half of the panel; invariants are in `video_list.py.md`.

Opening and closing the bar changes the room for the list, so both end in `_reflow`. The row to return to (`_anchor`) is an entry, not a page number: the pages can be cut again while the filter is on.

Reviewed: bbfcda92
