# src/flat_entries.py

Shapes yt-dlp's flat listing entries into rows. Split from `src/ytdlp.py`; callers are `ytdlp.py`, `src/feed_cursor.py` and
`scripts/owner/probe-home.py`. No yt-dlp import and no network.

- `FlatBatch` is the one collector of a fetch (used by `ytdlp._extract_videos` and `FeedCursor.take`): drop skipped ids, reuse fresh details or call `cache.put_video`,
  record the id, and fire `on_first_batch` once. A cursor passes its own `ids` list so it spans batches.
- `is_playable_video` accepts only an 11-character video id that is not a playlist or channel row.
- `playlist_row(entry)` is the one place a flat entry becomes a playlist or Mix list row on Home (`_is_playlist`, `_playlist_name`, `url`,
  thumbnail); `FeedCursor(playlists=True)` calls it before `is_playable_video`.
- `subscribed_channel_row` takes the avatar from the `thumbnails` list and adds `https:`: a Modern card has no other way to learn it.
- `best_thumb_url` is imported inside the functions: `src.ui.thumbnail` imports the cache, which creates its directories at import.

Reviewed: 399e4266

The raw feed iterator supplies UTC timestamps. Normalisation derives the date that playlist processing would have supplied. A fresh player result contributes its details without copying view-specific flags or renewing its expiry.

The listing replaces the shared cache row after copying the player fields. This prevents the next cache read from restoring a history timestamp or playlist context.
