# Source benchmarks

> Verified: 2026-11-30 09:29 · Sources: `scripts/bench-sources.py`, `src/innertube.py`, `src/streams.py`, `src/thumbnail_http.py`

`scripts/bench-sources.py [runs]` times each rung of the source ladder (`docs/features/sources.md`) with anonymous
requests: no cookies, no browser profile, no media download. Run it from the network you care about; results depend on it.

## 2026-11-15, macOS, home network behind a TLS-inspecting proxy (video `dQw4w9WgXcQ`, 5 runs; yt-dlp 3 runs)

| Operation | ok | p50 ms | max ms |
|---|---|---|---|
| Thumbnail GET `i.ytimg.com` | 0 of 5 | n/a | n/a |
| oEmbed | 5 | 163 | 248 |
| Channel RSS `feeds/videos.xml` | 0 of 5 | n/a | n/a |
| InnerTube `/player` | 5 | 219 | 243 |
| InnerTube `/search` | 5 | 871 | 1115 |
| InnerTube `/browse` (channel videos) | 5 | 399 | 510 |
| yt-dlp stream resolve (`ba/b`) | 3 | 3005 | 4608 |

## What it says

- **InnerTube beats yt-dlp by 3.4x to 14x** for what it can serve: `/player` 219 ms, channel `/browse` 399 ms, `/search` 871 ms against
  3.0 s for a yt-dlp resolve. Search and channel info use InnerTube.
- **RSS returned HTTP 404 for all three channels tried (superseded: RSS was removed on 2026-11-16, see `docs/decisions/feeds-and-paging.md`)** (the URL is valid: a `UC…` id with `channel_id`, the documented form; a second check the same day also got nothing for the uploads-playlist form `playlist_id=UULF…`. Public reports from late October 2026, including one 404 for the Google Developers channel itself, describe a YouTube-side outage of `feeds/videos.xml`, not a client mistake; reports from May 2026 describe it as working, so it comes and goes) (Rick Astley, Google Developers, YouTube Spotlight) from this network. Do not make
  RSS the primary source for the subscription feed. - **`i.ytimg.com` fails TLS verification here** (self-signed certificate in the chain, a proxy). the app trusts the macOS keychain there, and retries without verification only with `insecure_thumbnails: true`. The benchmark does not, so it shows 0; derived thumbnail URLs (step 1) work, but the fetch path
  keeps both. Timing of the thumbnail rung is not measured.
- `/search` is the slowest InnerTube call; its payload is large. Request only the first page and cache by query.

## 2026-11-15, yt-dlp stream resolve variants (`scripts/bench-sources.py 2 --streams`, 3 public videos x 2 runs)

| Variant | ok of 6 | p50 ms | max ms |
|---|---|---|---|
| baseline: fresh `YoutubeDL`, `ba/b`, manifests kept | 6 | 1246 | 2664 |
| (a) one warmed `YoutubeDL`, reused | 6 | 1220 | 1711 |
| (b) format `140/251` | 6 | 1427 | 2155 |
| skip dash and hls manifests | 6 | 1161 | 1440 |
| (c) `player_client=web_safari` | 2 | 1350 | 1907 |
| (c) `player_client=tv` | 0 | 1323 | 1413 |
| (c) `player_client=ios` | 0 | 1284 | 1605 |
| (c) `player_client=mweb` | 6 | 2438 | 3046 |

Nothing reaches the 1.5x bar: the best variant (skipping manifests, 1.07x) is inside the run-to-run spread, and it is the setting that
degraded format selection before (`docs/code/src/ytdlp.py.md`). Reusing a `YoutubeDL` saves nothing; the time is in the player request
and the JS challenge, not in object setup. `tv`, `ios` and most `web_safari` resolves fail without a PO token (ok column); `mweb` works but
is 2x slower. Nothing was wired. The baseline resolved in 1.2 s in this run against 3.0 s in the first benchmark, so the network or
YouTube's response moved more than any variant does; re-run before drawing conclusions on another network. The sample id `jNQXAC9IJRE`
was replaced by `kJQP7kiw5Fk` because it now reports "unavailable".

## 2026-11-30, where a stream resolve spends its time (macOS, 2 public videos, 1 run each, requests spaced)

Times exclude the spacing, so they are close to what the app pays on an uncached video.

| Clients | total s | JS challenge and parsing s |
|---|---|---|
| default (`tv_samsung`, `visionos`) | 2.3, 2.7 | 0.9, 0.8 |
| `visionos` only | 1.8, 1.3 | 0.2, 0.2 |
| `tv_samsung` only | 2.4, 1.8 | 0.8, 0.8 |

The watch page took 0.4 to 1.3 s, each player request 0.15 to 0.5 s, the HLS manifest about 0.2 s, and the one-byte check of the stream about
0.05 s. `player_skip=webpage` was not measured to a conclusion: its second video was answered with "Sign in to confirm you're not a bot".
Two videos and one run each are too few to rank clients by speed. The player client choice stays yt-dlp's (`docs/decisions/playback.md`).
