# src/innertube.py

Stdlib-only client for YouTube's InnerTube endpoints, used where yt-dlp is too slow: `/player` for video details (~220 ms) and `/browse` for a channel's tabs (Videos about 600 ms for 30 entries, Shorts, Live, Playlists) with continuation pages. Callers: `src/tui/screens/mixins/detail_focus.py` (details) and `src/tui/screens/mixins/channel_content.py` (channel videos and playlists, falling back to `ytdlp.fetch_channel_videos` / `fetch_channel_playlists` when empty).

Three files: `innertube.py` sends the requests and owns the public `fetch_*` and `search` functions, `innertube_pages.py` reads whole replies, `innertube_rows.py` turns one list item into an entry.

## Transport

Timeouts are fixed per endpoint, not per caller: 12 s for channel, playlist and Mix pages, 3 s for focused video details, 8 s for the other POSTs, 2 s for suggestions.

`_request` (shared by `_post_json` and `fetch_suggestions`) sends requests over a per-thread keep-alive `http.client.HTTPSConnection` (default context, so certificates are verified; no cookies or auth headers). A reused connection that the server has closed fails on first use; that one failure is retried on a fresh connection, and a failure on a fresh one returns None. A non-200 status or malformed JSON returns None without a retry. `_post_json` itself retries once after `_RETRY_DELAY_S` (1 s, via the injectable `_sleep`) on 429, 5xx or no response; with `strict=True` (used by `search` for its first page and by later browse pages) the second failure raises `RateLimited`/`NetworkDown`. Per-thread, not shared, because `http.client` connections are not thread-safe and the workers are independent. Live check 2026-11-15: `/player` 185 ms on the first call, about 118 ms after, against 157 to 219 ms per call with `urllib` (new TLS handshake each time).

## Invariants

- Metadata only. `/player` no longer returns `streamingData` without a Proof of Origin token, so stream URLs always come from yt-dlp (`src/streams.py`). See `docs/decisions/cookies-and-auth.md`.
- Unauthenticated: no cookies, WEB client context with a pinned client version. If YouTube starts rejecting the version, requests return nothing and callers fall back.
- Except for later pages (see "Channel tabs and pages"), every failure (network, decode, unexpected shape) returns None or `[]` and logs at debug level. Callers must treat empty as "try the fallback".
- Returned dicts mimic yt-dlp info dicts (`upload_date` as `YYYYMMDD`, `uploader_id` as `@handle`). Details carry `_innertube: True`; browse entries are `_type: "url"` with `view_count_text`, `published_text` and `duration_text` as displayed.

## Limits

- Parsing follows YouTube's current `lockupViewModel` layout; a layout change yields an empty list rather than an error.
- The Videos selector is newest-first. A popular-sort variant was not reliable, so no function here takes a sort; the channel screen sends other sorts to yt-dlp.
- View counts parse from localized English text ("1.2M views"); other languages parse to None. The request pins `hl: en`.

## Search and channel info (optimization plan step 2)

`search(query, sort=, kind=)` posts `/search` and follows `continuationItemRenderer` tokens (`/search` with `{"continuation": token}`) up to
`_MAX_SEARCH_PAGES`. One page is about 0.9 s, so 50 results cost about 2.7 s (benchmark, `docs/guides/benchmarks.md`). `videoRenderer`, `channelRenderer`, `playlistRenderer` and playlist `lockupViewModel` rows become entries (`_is_channel` / `_is_playlist` rows as on Subscriptions and the channel Playlists tab); shelves and ads are dropped. `_MAX_SEARCH_PAGES` is 12 (about 200 results). `search_params(sort, kind)` builds the `params` blob (sent with the first request only): `CAI=` date, `CAM=` views, `EgIQAQ==` video, `EgIQAg==` channel, `EgIQAw==` playlist, and the two messages joined for a combination. Fixture `innertube_search_mixed.json` is a hand-trimmed recorded-shape page. Rows carry
`published_text` ("4 years ago"), not `upload_date`: search gives no exact date, and the list row falls back to the text.

`fetch_channel_info` takes a channel URL, resolves a `/@handle`, `/user/` or `/c/` URL to a `UC…` id with `/navigation/resolve_url`
(skipped when the URL already has `/channel/UC…`), then reads `/browse`. Name, description, avatar and `vanityChannelUrl` come from
`metadata.channelMetadataRenderer`. The subscriber count is not a field: it is a text node ("4.56M subscribers") found by regex anywhere
under `header`, because the header is a view-model tree that changes shape. If the count disappears, `innertube_pages._SUBSCRIBERS` is the place to look.
The avatar is the largest size in `avatar.thumbnails` (900 px).

Both return empty/None on any failure; `ytdlp.fetch_search_batch` and `ytdlp.fetch_channel_info` then fall back to yt-dlp. Parser tests use
trimmed recordings in `src/tests/fixtures/innertube_*.json` (recorded 2026-11-15); refresh them when a parser breaks.

## Channel tabs and pages

`fetch_channel_page(channel_id, tab, token)` is the one /browse reader for the channel tabs (`CHANNEL_TABS`: videos, shorts, live, playlists). The first request sends `browseId` plus the tab's `_CHANNEL_TAB_PARAMS` selector (a base64 protobuf holding the tab name); every later request sends only `{"continuation": token}`. `innertube_pages.browse_items` reads the rich grid (videos, shorts, live) or the playlist grid from a first response, or `onResponseReceivedActions[0].appendContinuationItemsAction` from a continuation. `next_token` takes the trailing `continuationItemRenderer`. The result is a `ChannelPage(entries, token)`; a failed first page is empty with no token, and a failed later page (a `token` was given) raises a `SourceError`, so it is never mistaken for the end of the list. The same holds for `fetch_playlist_page` and `fetch_mix_page`; `fetch_channel_playlists`, which walks several pages itself, keeps what it has read. The channel screen keeps the token and asks for the next page itself (`src/channel_pager.py`); `fetch_channel_videos` (first page of Videos) remains for `scripts/canary-live.py` and `scripts/bench-sources.py`.

- Checked live on 2026-11-18 (anonymous, a public channel): the `videos`, `shorts`, `live` and `playlists` tabs return rows, and Videos, Live and Playlists continue with tokens (Shorts returned one page). The Shorts rows carry no duration. The channel fixtures `innertube_channel_videos*.json` and `innertube_channel_shorts.json` are still hand-written, not recordings.
- Live rows set `is_live`. A Live-tab row for a finished stream carries "Streamed N days ago" in `published_text`.
- `fetch_channel_info` also returns `video_count` (the "442 videos" header text), `joined` (a header text starting "Joined"; seen empty live on 2026-11-18, as is `video_count`: the current header does not carry either, so the stats line shows what it has) and `tabs` (which of `CHANNEL_TABS` have a tab title in the first response; the screen hides the rest).
- Popular and oldest sorts (the filter chips in the rich grid header) are not read: see the 2026-11-18 entry in `docs/decisions/feeds-and-paging.md`.

`fetch_playlist_page(playlist_id, token)` is the same shape for a playlist: `browseId` is `VL` plus the id, YouTube now serves playlist pages as `lockupViewModel` videos inside the section's `itemSectionRenderer` (recorded 2026-11-18: fixture `innertube_playlist_videos_lockup.json`), with the token in a sibling `continuationItemViewModel`; `innertube_pages.browse_items` and `next_token` read that, and `innertube_rows.video_from_lockup` is shared with the channel grid (the uploader and `channel_id` come from the first metadata part's channel link). The older `playlistVideoRenderer` layout (hand-written fixture) is still read. Rows without an id (deleted or private videos) are dropped.

The first page of a playlist (no token) also returns the header as `ChannelPage.info` (`playlist_info`, recorded 2026-11-22, fixture `innertube_playlist_page_header.json`): `title` and `description` from `metadata.playlistMetadataRenderer`, `owner` and `owner_id` from the "by Name" avatar-stack part of `pageHeaderViewModel`, `video_count` and `view_count` from the "50 videos" / "62,909 views" parts, `updated` ("Updated 4 days ago") from the sidebar stats, `thumbnail` from the microformat. An alert and no header (`innertube_playlist_unviewable.json`) gives `{"playlist_id", "unavailable": <YouTube's text>}`. Mixes (`RD…`) answer `browse` with "This playlist type is unviewable."; they only load through `/next` (see [decisions/playlist-page.md](../../decisions/playlist-page.md)).

## Channel playlists

`fetch_channel_playlists` calls `fetch_channel_page(..., "playlists")` and follows the grid's continuation up to `count` (80) or `_MAX_PLAYLIST_PAGES`. Live check 2026-11-15: 80 playlists in 1.0 s over 3 requests. Only `lockupViewModel` items with
`contentType` `LOCKUP_CONTENT_TYPE_PLAYLIST` are kept. Entries carry the keys the list row and `MainScreen._activate_entry` use
(`_is_playlist`, `_playlist_name`, `title`, `thumbnail`) plus `id`, `url`, `webpage_url` and `playlist_count` (from the "N videos" overlay
badge). The thumbnail is the first video's, from `collectionThumbnailViewModel`. Fixtures: `innertube_playlists.json` (first page, trimmed to
3 items and the continuation token) and `innertube_playlists_more.json` (continuation page), recorded 2026-11-15 from Google Developers.

## Search suggestions

`fetch_suggestions(query)` GETs `https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q=<query>` through `_request` (same verified-TLS connection helper; only `User-Agent` and `Accept` headers, no cookies, no account). Timeout 2 s, body read capped at 16 KB (a longer reply is cut, fails to parse and the connection is dropped). `parse_suggestions` reads `[query, [suggestion, ...]]` and returns `[]` for anything else; every failure returns `[]`. Used only by `SearchModal`.

`fetch_video_details` returns None for a local file id (`local_files.is_local_id`): a file of the Local tab is never sent to YouTube.

Focus uses `_post_once` so abandoned rows release workers quickly. A later visit retries a failed lookup.
