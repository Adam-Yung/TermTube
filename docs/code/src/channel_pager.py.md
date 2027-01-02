# src/channel_pager.py

Paging state of one channel tab, kept out of `ChannelScreen` so the stop conditions are testable without a terminal. It holds the continuation token (never re-reads an earlier page), the number of entries loaded, whether a fetch is in flight, and the footer note.

- `wants_more(entries_left, page_size)` is true when at most `CHANNEL_LEAD` (40) entries, or two pages, are left from the page on screen on, while a token exists and no fetch runs. The first batch is 30 entries, so the next one starts as soon as it is shown.
- `MAX_CHANNEL_ENTRIES` (200) caps the tab. `finish` trims the batch that crosses it and drops the token, so the note reads "first 200 shown".
- An empty page with no token ends paging. A failed one (`fail`) keeps the token but stops fetching ahead, so a dead network is not asked on every page change; the user asking for the next page tries again. An expired token fails each time and `r` reloads the tab.
- Touched from the UI thread only (`ChannelScreen` applies results through `call_from_thread`); there is no lock.

- `start(count, token, total)` keeps the list's own length when a playlist header gave one; `note()` then reads `first 200 of 1,234 shown` once the cap is reached and the total is larger.

Reviewed: 9221c3dc
