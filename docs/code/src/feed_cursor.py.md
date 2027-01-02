# src/feed_cursor.py

One lazy, flat yt-dlp listing of an account feed (Home, History on YouTube, Watch Later) that is advanced in steps. The loader keeps one `FeedCursor` per loaded view, so the next batch continues where the last one stopped instead of re-reading the feed from the top and filtering `skip_ids`.

- `take(count, skip_ids, on_first_batch=, first_batch_size=)` opens the listing on first use with `process=False`. Even with `lazy_playlist`, yt-dlp processes the whole listing before returning it. The cursor limits the raw iterator to 1000 rows, then pulls rows until `count` playable, unskipped entries exist. Entries are collected by `flat_entries.FlatBatch`, like `_extract_videos` does (cached with `put_video`); `ids` collects them for `cache.put_feed`. An exhausted iterator releases the extractor immediately. A later close is harmless.
- Thread rules: `take` holds a lock, so the generator is only ever advanced by one thread at a time. `close()` may come from any thread (view change, quit): it sets the cursor's cancel event (registered with `ytdlp.new_cancel_event`, so `ytdlp.cancel_all` closes it too) and closes the extractor itself when no `take` runs; a running `take` stops before it reads the next row and closes the extractor as it returns.
- Only a network failure before the first row can retry. A tab switch or shutdown interrupts that wait. A successful empty listing ends immediately. A rate limit or sign-in error goes straight to the loader, and the latter invalidates the account jar. After partial results the cursor drops the failed iterator and reopens on the next take with `skip_ids`.
- Not exercised against YouTube: whether the live generator keeps paging across calls with the extractor left open is `[verify live]`; the tests use both a fake extractor and real yt-dlp with a local generator.
- `FeedLoaderMixin._revalidate` also uses it: a stale-but-valid Home cache is read once behind the shown rows; the cursor then stays the view's cursor.

- `playlists=True` (Home only) keeps playlist and Mix rows: `flat_entries.playlist_row` turns a `YoutubeTab` entry with a `playlist?list=` url into a list row (`_is_playlist`, id = the list id). The other account feeds list videos and keep dropping them. **[verify live]**: that the signed-in Home returns such entries was read from yt-dlp's `_extract_lockup_view_model`, not seen with real cookies.

Reviewed: c5f2173c Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
