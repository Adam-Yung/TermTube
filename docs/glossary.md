# Glossary

| Term | Meaning |
|---|---|
| Entry | The dict describing one row: a video, a channel (`_is_channel`), a playlist (`_is_playlist`) or a library file (`_local_path`). |
| Page | As many entries as fit the list at its current height. The list shows one page and never scrolls; `h`/`l` move between pages. |
| Stash | The 20 unseen home-feed entries (a whole page if that is more) saved on exit and shown as page 1 on the next launch, before any network call. |
| Suppression | Played videos are hidden from future home feeds (LRU list in `cache.py`). |
| Dwell | The 100 ms / 150 ms pause after a cursor move before the metadata fetch / thumbnail render starts. |
| Session counter | An integer a worker captures at start; a result whose counter is stale is dropped. Used for focus, thumbnail, avatar and audio. |
| Worker group | The `group=` of a Textual `@work`. `exclusive=True` cancels the older worker of the same group on the same node. |
| Audio controller | `app.audio`: owns the background mpv process, queue and state; screens only mirror it. |
| InnerTube | YouTube's internal JSON API (`/youtubei/v1/...`). `src/innertube.py`. |
| Source ladder | The ordering of data sources from cache to yt-dlp. `docs/features/sources.md`. |
| Gate | `scripts/verify.sh`: lint, tests and doc checks; passes only if it prints `GATE-OK`. |
| Pipeline | The GitHub workflow `test.yml`: gate, real installer and e2e on Linux, macOS and Windows. `docs/guides/ci.md`. |
| Canary | `scripts/canary-live.py`, weekly: does live YouTube still parse. Not a gate. |
| Managed bin | The folder of Deno, ffmpeg and mpv that TermTube installs and looks in (`~/.local/termtube-deps/bin`). |
| Installed app | The copy in `~/.local/share/TermTube` with its own venv, distinct from the checkout. `docs/guides/environments.md`. |
| Mirror | The `docs/code/<path>.md` file for a source file. |
| Removal | A tab's description of `D`: remove, restore (undo), reload, question. `ListToolsMixin` runs it. |
| Library rail | The left column of the Library tab: All downloads, Videos, Audio, one entry per playlist. |
| Store | `src/store.py`: the locked, atomic, versioned JSON file behind history, playlists, search history and the Library index. |
| Search stack | `src/search_stack.py`: the session's searches, so Backspace returns to the previous results at their page and row. |
| Resume point | Where playback stopped (`resume_s` in history), saved by `src/progress.py` every 5 s and on stop. |
