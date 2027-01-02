# src/cache.py

Disk cache under the platform cache dir: video metadata JSON, feed id lists, suppression state, the home quick-start stash, thumbnails, and pinned playlist copies. Callers: feed loader and fetchers (`src/ytdlp.py`), detail panel, playlist modal, `src/tui/app.py` (startup pruning). History: `docs/decisions/feeds-and-paging.md`, `docs/decisions/thumbnails.md`.

## Layout

- `videos/<id>.json`: slim yt-dlp entry plus `_cached_at`. `_FAT_FIELDS` (formats, subtitles, heatmap, ...) are stripped on write: about 48 KB becomes about 2 KB.
- `feed_<key>.json`: `{ids, format, _cached_at}`; a file whose `format` is not `FEED_FORMAT` (2: Home rows may be playlists and Mixes) counts as missing, so a cache written before that is refetched once; the TTL comes from the function given to `Cache` (the app passes `config.cache_ttl`, which validates; the default is the built-in time of the key). Search feeds use key `search_<hash>` and share the `search` time.
- `feed_home_stash.json`: up to 20 full entries saved at exit so the next boot shows content at once.
- `playlist_videos/`, `playlist_thumbs/`: copies of playlist members. Pruning only touches `videos/` and `thumbs/`, so a pinned video survives eviction. `pin_video` takes the entry the caller holds (the playlist modal passes the row it was opened on, so a video that is no longer in `videos/` still pins) and strips the fat fields like `put_video`.
- `suppressed.json`: ids hidden from the home feed.

## Invariants

- `_read_mapping` is the one reader of these files: missing, unreadable, bad JSON, bad UTF-8 or not an object all read as missing, so the data is fetched again and the file rewritten.
- Writes go through `_atomic_write` (`plat.atomic_write` with failures swallowed) under one module-wide `_write_lock`, because enrichment threads write concurrently. Readers never see partial files. A write that fails is dropped silently. `get_feed` and `feed_age` share one reader (`_read_feed`), so both apply the same TTL and format rules.
- A 64-entry in-memory LRU fronts `videos/`. `get_video` honors the `metadata` TTL; `get_video_raw` ignores it and falls back to the pinned copy, which is what feed rebuilds and the library use.
- Pruning uses file mtime as age. That is valid because `put_video` always rewrites the file.
- A video is suppressed when it is played (`suppress_video`). Past 2000 ids the oldest go, down to 1500. A `focus_counts` key left in an older file is ignored.
- Suppression state loads lazily, once per process, under `_suppression_lock`.

## Limits

- `clear_all` removes feeds, videos and thumbnails (and the RAM copies, so a cleared video is not served back) but leaves the stash, suppression state and pinned playlist copies. It returns the file count for the Settings "Clear cache" message.
- No cross-process locking: two TermTube instances can interleave writes (each write stays atomic; last writer wins).

`pin_thumb(video_id, source=None)` pins `source` (a downloaded file's normalised JPEG) when given, else the cached thumbnail. The download modal pins every finished download with `pin_video` (public fields only) and `pin_thumb`.

- `feed_age(key)` is the seconds since the feed id list was written, or None when missing or past its TTL (Home revalidation compares it with `cache_ttl.home_revalidate`).

- `suppress_video` ignores local file ids: they would push real ids out of the 2000-entry list.

`private` is a callable the app wires to `config.incognito`. While true, `put_video` keeps the entry in memory only, `put_feed` writes nothing (an id
list without its entries on disk could not be shown), `private_view` gives a copy that stays that way for a search submitted incognito, and `suppress_video` does nothing: the suppression file is a
list of what was watched. Account feeds loaded incognito are therefore refetched later.

Reviewed: 0cdc3eb3

`prune_old_thumbnails` holds the cap on pictures (7 days, 1200 files): the cards of the Modern look need many small ones (`docs/decisions/thumbnails.md`, 2026-12-26).

A flat listing that reuses player metadata passes its original timestamp to `put_video`. This keeps the new row available without renewing the older details.
