# src/tui/screens/mixins/feed_paging.py

Next-batch loading for feeds and search (`feed_extend` group), split from the loader. `feed_loader.py.md` describes when it runs.

- While the loader is filling a stash or an early batch, `_opening_feed` prevents a second fetch. A request past the end sets `_pending_show` for the incoming rows. When the first batch has no tail, Classic restores the final row.
- One extension per view at a time; a second request only makes the pending result show when it lands.
- Home takes up to three cursor batches until one yields a row not already played.
- `_extend_feed` is handed the panel, for the reason given in `feed_loader.py.md`.
- Fetching ahead starts by rows left, the page on screen included: 40 (Search 20), or two pages (Search one) on a screen that shows more. Page numbers would make a small window fetch late and a tall one early. Only a page action asks, never a resize.
- `_adopt_loader_session` must run first on the thread, so `_ui` calls made while fetching (opening a cursor, counting hidden rows) are dropped after a view change.

The next batch of a private search frame also uses `Cache.private_view()`.

`panel.stop_waiting()` and `panel.note_extended()` say that a wait is over and that rows arrived; the panel decides what the user sees of it.

Reviewed: 3f2e7a7f Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
