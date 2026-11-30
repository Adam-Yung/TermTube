# src/streams.py

Resolves a video id to direct stream URLs with yt-dlp, caches them, and hides CDN warm-up latency before mpv opens them. Callers: focus and first-row prefetch (`request_prefetch`), the play path (`resolve_for_playback`), and the playback retry (`re_resolve`). History: `docs/decisions/playback.md`, `docs/decisions/cookies-and-auth.md`.

## Invariants

- `codec_sort` is the `format_sort` of every resolve: `res`, `fps`, then `vcodec:vp9` (yt-dlp's limit syntax: VP9 first, then HEVC and H.264, then what is above VP9, which is AV1 and 10-bit VP9). Resolution and frame rate are listed first so the codec preference never lowers quality. `prefer_av1` empties it.
- No cookies, ever. Authenticated requests got YouTube's degraded "tv downgraded player" response (HLS only). Options come from `base_opts(skip_manifests=False)`: DASH/HLS data is required for format selection. Audio ids resolve in about 1.9 s, video in 2.4 s.
- The URL cache is in memory only: CDN URLs are session-bound and expire in about 6 h (TTL 5 h), 40 entries, oldest evicted. Key is `"<video_id>:<format_spec>"`. All access holds `_stream_cache_lock`.
- One extraction serves both players. `AUDIO_FORMAT` and `VIDEO_FORMAT` resolve as `VIDEO_FORMAT`, and `_store` caches the result under both: the second URL is the audio one (`bv+ba` order), a single muxed URL serves both. A quality chosen in the picker resolves and caches only itself.
- Never two extractions of one thing at once. `_join_or_resolve` keeps an `Event` per running extraction in `_flights`; a second caller waits on it, checking `cancelled` every 0.1 s, with no time limit (the owner ends within yt-dlp's socket timeouts). The old 2 s limit started a second resolve beside a slow one, which slowed both. The cache is checked inside `_flights_lock`, so a caller cannot miss both the finished flight and its result.
- Playback that waited for a resolve which then failed tries once itself; the second `_join_or_resolve` call is a no-op when the URL is cached.
- Prefetch runs on one thread (`_LatestPrefetch`): the running resolve finishes, only the newest waiting request follows. Playback does not queue behind it unless it wants the same video, so at most two extractions run during a scroll.
- yt-dlp may report `available_at` on a format: YouTube starts serving the URL only then (it matches the skip time of a pre-roll ad) and answers 403 before. yt-dlp's downloader sleeps until it; mpv does not know. `_hold` records it per URL in `_not_before`, and `resolve_for_playback` and `re_resolve` sleep until then, in 0.1 s slices that check `cancelled`. Prefetch never waits, so a row focused long enough plays at once. The CDN probe's 1.5 s is far shorter than these holds (about 10 s) and does not replace this.
- A freshly resolved URL is not handed to mpv until `wait_for_stream_url_ready` returns. Symptom without it: mpv opens the URL before the CDN edge accepts the session token and fails or stalls. The probe is a 1-byte Range GET, 3 tries, 0.5 s apart; the wait is capped at 1.5 s and proceeds regardless.
- A URL that already sits in the cache is not re-probed unless younger than the warm-up window.
- The CDN event dict is capped at 25 entries (oldest dropped); a dropped event just means a caller does not wait.
- After a playback failure on a cached URL, call `re_resolve`: it drops that entry first (the other player's URL stays). Skipping that replays the same dead URL.

## Threading

Every function blocks and belongs in a worker thread. `resolve_stream_url` registers a cancel event with `src/ytdlp.py` unless the caller passes its own; `cancel_all()` aborts it at exit. Probe threads are daemons.

`resolve_stream_url` (and so prefetch, playback and re-resolve) returns None for a local file id (`local_files.is_local_id`).
