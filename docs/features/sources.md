# Where the data comes from

> Verified: 2027-01-02 04:07 · Sources: `src/ytdlp.py`, `src/innertube.py`, `src/feed_cursor.py`, `src/feed_cache.py`, `src/cache.py`, `src/errors.py`, `src/tui/screens/mixins/feed_loader.py`
> State: built
> Serves: `browse`
> Owns: `src/ytdlp.py`, `src/innertube*.py`, `src/flat_entries.py`, `src/feed_cache.py`, `src/feed_cursor.py`, `src/cache.py`, `src/errors.py`

## What it does

TermTube asks the cheapest source that can answer, and falls back one step when it cannot. Public data goes through YouTube's own web API
("InnerTube", anonymous, 0.1 to 1 s); only what truly needs yt-dlp uses yt-dlp (2 to 3 s).

## The source ladder

Each operation takes the first rung that returns the fields the UI reads, and keeps the next as fallback:

1. disk or memory cache;
2. derived from the video id, no request (thumbnail URLs);
3. a public static endpoint (`i.ytimg.com`, SponsorBlock);
4. InnerTube, anonymous;
5. yt-dlp.

A file of the Local tab takes none of these: every rung refuses its `local-…` id ([local-files.md](local-files.md)).

A faster source is adopted only if the benchmark (`scripts/bench-sources.py`) shows it clearly faster (p50 at least 2x for a new rung, 1.5x for a
yt-dlp variant), it returns every field the UI reads, and the slower one stays wired as fallback. No authenticated InnerTube.

## Sources by data

| Data | Source | Account | Fallback | Cached |
|---|---|---|---|---|
| **YouTube history** (History side list) | yt-dlp, `youtube.com/feed/history` | cookies (browser) | a message (browser signed out, or history paused) | id list 10 min (`cache_ttl.yt_history`); read-only, same loader and paging as Home |
| **Watch Later** (History side list) | yt-dlp, `youtube.com/playlist?list=WL` | cookies (browser) | a message | id list 10 min (`cache_ttl.yt_watchlater`); read-only, same loader as Home |
| **Home feed** | yt-dlp, flat listing of `youtube.com` | cookies (browser) | none (an empty feed explains itself) | id list 1 h (`cache_ttl.home`) plus a one-page stash for instant start |
| **Subscription list** | yt-dlp, `feed/channels` | cookies | none | about 1 h |
| **Search** | InnerTube `/search`; first page after one request, first 50 results, then 50 more each time you page, up to 200; `s` sort (relevance / date / views) and `t` type (all / video / channel / playlist) via the request `params` | no | yt-dlp `ytsearchN:` (plain search only) | by query, sort and type, 30 min |
| **Channel videos** (newest first) | InnerTube `/browse`, about 30 with durations | no | yt-dlp; other sorts (most viewed) always use yt-dlp | no |
| **Channel playlists** | InnerTube `/browse` playlists tab, following continuations up to 80 | no | yt-dlp | no |
| **Channel info** (name, subscribers, avatar) | InnerTube `/navigation/resolve_url` + `/browse` | no | yt-dlp | metadata cache, 24 h |
| **Video details** (description, views, likes) | InnerTube `/player`, metadata only, when you pause on a row | no | none (the row keeps its basic fields) | per video, 24 h |
| **Comments** (Modern look, 130 columns and wider) | InnerTube `/next`, two requests, top comments only, after the cursor rests 0.6 s; never retried, a 429 ends it for the session | no | none | in memory, last 100 videos |
| **Stream URLs** (audio, video) | yt-dlp (needs Deno to solve YouTube's JavaScript challenge) | **no, on purpose** | retry, re-resolve | in memory, about 5 h; one resolve gives audio and video, prefetched on focus, one at a time |
| **Downloads** | yt-dlp, then ffmpeg | no | none | files on disk |
| **Skip segments** | the SponsorBlock API (`sponsor.ajay.app`), 3 s timeout, sends only the first 4 hex chars of the video id's SHA-256 | no | none (no skipping) | 24 h |
| **Thumbnails** | `i.ytimg.com`, derived from the video id when a row has none | no | placeholder | JPEGs on disk, 7 days, 1200 at most |
| **Library, History, Playlists** | your disk | no | | |

Notes:

- **Subscriptions lists channels, not a video feed** (owner's choice): `Enter` opens the channel page.
- **Why not yt-dlp for everything?** It starts a Python extractor and a JavaScript solver per call: about 3 s for a stream URL, 3 to 14 times
  slower than InnerTube for what InnerTube can serve (`docs/guides/benchmarks.md`).
- **Why no account on InnerTube?** The web API never receives your cookies; only the yt-dlp calls for the account feeds (Home, subscriptions, YouTube history, Watch Later) do ([accounts-and-cookies.md](accounts-and-cookies.md)).
- **No RSS.** YouTube's channel feed endpoint (`feeds/videos.xml`) answered 404 for every channel, URL form and user agent from two networks
  in November 2026, so it is not used. The channel page needs nothing it provided.
- **InnerTube is undocumented.** A response shape can change without notice; parsers are small, tested on recorded fixtures, and every call falls
  back one step. A weekly canary (`scripts/canary-live.py`, GitHub `canary.yml`) checks the live shapes.
- A page is as many rows as fit the window ([ui.md](ui.md)). Home fetches 80 at a time and shows the first 15 as they arrive. It fetches the
  next 80 when 40 rows (or two pages, if that is more) are left, continuing the same open yt-dlp listing; YouTube history and Watch Later page the same way. The footer shows
  `loading 80 more…`, then the new total.
- A Home cache older than `cache_ttl.home_revalidate` (10 min) is shown at once and re-read behind it; new items are announced in the footer as
  `↑ N new · r to refresh`, never inserted under the cursor.
- Home hides videos already played: the footer counts them as `N hidden` and `Z` shows or hides them.

Code: `docs/code/src/innertube.py.md`, `ytdlp.py.md`, `streams.py.md`, `cache.py.md`. Decisions: `docs/decisions/feeds-and-paging.md`,
`cookies-and-auth.md`, `playback.md`.

## Search suggestions

While typing in the search prompt (2 or more characters, after a 250 ms pause) the partial text is sent to `suggestqueries.google.com` (anonymous, no cookies, 2 s timeout, 16 KB cap) and the answers are listed under the local history matches. This is the only request made before a search is submitted. `search_suggestions: false` (or the Settings toggle) stops it. Failures show nothing.

## Failures

A failed fetch is a typed error (`src/errors.py`), not an empty list; an honestly empty feed still shows the empty-feed dialog (Home) or "Nothing here" (account sources). The list shows `⚠ Network error · r to retry`, `⚠ YouTube is rate limiting this IP · try again in a minute`, or the sign-in message (Settings `,`, then `r`); only a real extraction failure on Home opens the yt-dlp update prompt. On a channel or playlist page a failed next page shows the same message in the footer; paging on tries it again. Video details make one request with a 3 s socket timeout. InnerTube search retries once after about 1 s on 429, 5xx or a failed connection; search then falls back to yt-dlp. The debug log pane says which source answered (`cache`, `innertube`, `yt-dlp`). Local tabs (History, Library, playlists) never touch the network.

## Code

`src/ytdlp.py`, `src/innertube.py` (with `innertube_pages.py`, `innertube_rows.py`), `src/flat_entries.py`, `src/feed_cursor.py`,
`src/feed_cache.py`, `src/cache.py`, `src/errors.py`.

## Rules that must hold

| Rule | Test |
|---|---|
| Fallback paging ends on a spent listing. Cancellation interrupts a retry. | `test_spent_listing_returns_without_reopening`, `test_fallback_cancellation_stops_a_retry` |
| Paging during the initial fetch uses the incoming rows. | `test_paging_during_first_batch_uses_the_arriving_rows` |
| A cached feed updates its hidden count by batch and skips playlist stream requests. | `test_cached_home_updates_the_hidden_count_once_per_batch`, `test_cached_playlist_never_resolves_as_a_video` |
| Empty and rate-limited feeds stop immediately. Leaving interrupts network backoff. | `test_empty_listing_ends_without_retry_and_releases_extractor`, `test_rate_limit_does_not_retry_the_listing`, `test_cancelling_in_retry_wait_keeps_the_extractor_closed` |
| InnerTube is anonymous. | `test_post_sends_no_cookie_header` |
| A faster source keeps the slower one as fallback. | `test_ytdlp_search_uses_innertube_then_falls_back`, `test_channel_screen_videos_use_innertube_then_ytdlp` |
| When every cached row is hidden, Home fetches a new batch and updates the index. | `test_all_hidden_stale_home_reads_the_cursor_and_replaces_the_index` |
| Home reads ids and age together. | `test_home_reads_the_cached_index_once` |
| Hidden rows leave room for later cached videos. | `test_cached_home_reads_past_a_hidden_batch` |
| Home shows the first 15 before yt-dlp reads the rest. | `test_home_first_paint_does_not_drain_yt_dlp` |
| A flat listing keeps fresh player details without renewing their expiry. | `test_new_listing_preserves_fresh_video_details` |
| A stalled focus lookup skips the delayed retry. | `test_focus_does_not_retry_a_stalled_player_request` |
| A failure is not cached as a feed. | `test_a_failed_feed_is_not_cached` |
| A failed later page of a channel or playlist is said, never taken for the end of the list. | `test_a_failed_later_page_raises_while_a_failed_first_page_is_empty`, `test_a_failed_next_page_says_why_and_the_next_page_key_tries_again` |

## Limits

- Only the first page of an InnerTube search and the later pages of a channel, playlist or Mix report a typed failure; other InnerTube failures read as empty and the caller falls back.
- The paging of a live account feed through one open listing is not verified against YouTube.

## How to check it

`src/tests/unit/test_innertube_parsers.py`, `src/tests/unit/test_feed_cursor.py`, `src/tests/unit/test_source_errors.py`, `src/tests/unit/test_cache.py`; live shapes with `scripts/canary-live.py`.
