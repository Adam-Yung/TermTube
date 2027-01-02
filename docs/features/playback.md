# Playback: audio and video

> Verified: 2027-01-02 03:54 · Sources: `src/tui/audio_controller.py`, `src/tui/audio_launch.py`, `src/tui/audio_queue.py`, `src/player.py`, `src/streams.py`, `src/tui/screens/watch_modal.py`, `src/progress.py`, `src/tui/screens/mixins/playlist_rows.py`, `src/tui/screens/watch_decoding.py`
> State: partial
> Serves: `playback`
> Owns: `src/tui/audio_*.py`, `src/player.py`, `src/mpv_ipc.py`, `src/streams.py`, `src/sponsorblock.py`, `src/progress.py`, `src/playlist_fetch.py`, `src/tui/segment_skip.py`, `src/tui/screens/watch_*.py`, `src/tui/screens/queue_screen.py`, `src/tui/screens/quality_modal.py`, `src/tui/screens/mixins/audio_bar.py`, `src/tui/screens/mixins/playlist_rows.py`, `src/tui/widgets/segment_bar.py`

## What it does

Both go through **mpv**, driven by TermTube. Audio runs headless in the background and keeps playing while you browse; video opens an mpv window.

## Audio (`a`, `A`, `e`, `>`, `<`, `q`, `Space`, `x`, `[ ] { }`, `0`-`9`)

- One **audio controller** (`app.audio`, `src/tui/audio_controller.py`) owns the mpv process, the queue and the position polling for the whole app. Screens only
  mirror its state, so music survives opening a channel page, a menu or a download.
- `a` plays now (replacing the current track, keeping the queue); `A` asks for a quality first. `e` queues; with nothing playing it starts
  playback. `>` skips to the next queued track; `<` goes back to the track played before it (the current one returns to the head
  of the queue). The played tracks are forgotten by `x`, a new playlist and the end of the queue. `x` stops and clears the queue. The queue is in memory: quitting drops it.
- `q` opens the **queue page** from the main and channel pages (empty, with a hint, when nothing is queued): the playing track first with a
  `NOW PLAYING` badge, then the upcoming ones, with thumbnail and details beside the list. `J` `K` reorder the highlighted upcoming track,
  `D` removes it, `c` clears every upcoming track (the current one keeps playing), `u` undoes a remove or clear (until you leave the page),
  `Enter` or `a` plays it now (the tracks before it stay queued). `d` `y` `p` `b` and the transport keys work there too; `q`, `Esc` or
  `Backspace` goes back. The list follows the queue live. The playing track cannot be moved or removed: `>` skips it, `x` stops audio.
- A track is never both playing and queued: starting a queued track takes it out of the upcoming list.
- Pressing `a` on the track that is already playing says so instead of restarting it. `Space`, `x`, `>` with nothing playing, and `>` with an empty
  queue, say so too.
- **Where the audio comes from.** A YouTube video: the stream URL is resolved by yt-dlp (about 4 s on a slow machine; usually already cached because the row was
  prefetched when you paused on it, and one resolve covers both `a` and `v`. Pressing play while it still runs waits for it), warmed against the CDN, and handed to mpv as a direct URL. A **local file** (Library, downloads, the Local tab): handed to mpv as a plain file; a Local tab file gets no SponsorBlock lookup.
- **YouTube's wait.** Some new stream addresses carry a time, usually a few seconds away (the skippable part of an ad a browser would show),
  before which YouTube may refuse them. TermTube asks for one byte and plays at once if it is served. Only while it is refused does TermTube
  wait, showing only the usual buffering indicator, and it starts as soon as the address is served.
- mpv is started with its own control channel (a Unix socket, or a named pipe on Windows) and polled once a second for position, length and pause
  state. Seeks and pause are commands on that channel. A second per-track channel name keeps a dying mpv from answering for the next track.
- **Failure handling.** If mpv exits abnormally it is relaunched up to three times, re-resolving the stream URL each time (the usual cause is an expired
  URL). After the third failure a notice says why (first line of mpv's stderr, translated for common cases) and the queue moves on.
- **SponsorBlock.** When enabled, skip segments for the video are fetched in the background (3 s timeout, cached a day; playback does not wait for them) and the player seeks past
  a segment automatically (`auto_skip`), timing an extra poll for a segment's start. The progress bar marks the segments.
- **History.** A track enters History when mpv first reports a position, so a failed launch never leaves a row.
- **Resume.** The position is saved while you play (every 5 s of watching, and when you stop, switch tracks, close the player or quit). Playing the
  same video again, audio or video, from History or anywhere else, starts there and says "Resuming at 12:34". Nothing is resumed below 10 s, from
  95 % of the length (that counts as finished and clears the point), for live streams, or with `resume_playback: false`. To start over press `0`.
  History rows show `▶ 2:05 / 10:00`. It needs History on: no record, no resume. In incognito (`Ctrl+N`) saved points are used but never changed.
- **Watch time.** `seconds` on the history record counts time actually played: pauses and seeks add nothing, and a step between two polls over 3 s
  is treated as a seek. `plays` counts starts. `s` on the local History tab sorts by recent (day headers), most watched (plays, then time) or longest
  watched; the sort lasts for the session and the other two orders have no day headers.
- Audio is refused with a hint for channel rows.

## Video (`v`, `V`)

- The window decodes in hardware where the machine can (`--hwdec=vaapi,nvdec,vdpau` on Linux, which skips the Vulkan decode that was broken on NVIDIA; `auto-safe` elsewhere), which saves most of the CPU video playback would use.
- Many graphics cards cannot decode AV1, so at the same resolution and frame rate VP9 or H.264 is chosen over it. AV1 plays only when
  nothing else offers that quality. Settings → "Prefer AV1 video" (`prefer_av1`) restores yt-dlp's own order; it applies to streams
  resolved from then on. Downloads are not affected.
- If mpv still decodes on the processor, one warning says so with the codec and what to try.
- The mpv window takes no screenshots: `s`, `S`, `Ctrl+s` and `Alt+s` do nothing (`test_the_mpv_window_takes_no_screenshots`).
- `v` opens an mpv window with the video and a small modal in the terminal showing progress and the same transport keys (`Space`, `h l`/arrows and
  `[ ]` seek 5 s, `H L` and `{ }` 10 s, `0`-`9`, `q`/`Esc` stop).
- Stream resolution, retries, SponsorBlock and resume work as for audio. A local file plays directly.
- **Playlist rows.** `v`, `a` and `e` on a playlist or Mix row (Search, Home, a channel's Playlists tab) or on a Library rail playlist
  act on the whole list without opening it: up to 200 videos are read first ("Loading the playlist…"), then `a` replaces the track
  and queue, `e` queues, `v` starts a video run. A result that arrives after another play, stop or playlist request is dropped.
- **Video run.** One mpv window per video, the header says "3 / 50". The end of a video starts the next; `>` / `<` step (terminal or
  mpv window); `q`, `Esc` or closing the window ends the run. A video that fails is skipped; three failures in a row end the run.
- **Video is refused while audio plays** (`v`, `V` and the menu entries): the two would overlap. Stop audio with `x` first.

## What can go wrong

| Notice | Meaning |
|---|---|
| `mpv was not found` | mpv is not in the managed folder; run setup (`termtube --update`) |
| `✗ Audio failed: <title> (<reason>)` | three launches failed; `termtube --debug` writes mpv's own log beside the app log (audio and video each) |
| Buffering, then nothing | yt-dlp could not resolve the video (age gate, removed, blocked); the debug log has the error |

## Where it lives

`src/tui/audio_controller.py` (state, threads, polling), `src/player.py` (mpv commands, IPC, the shared launch-and-retry loop `run_mpv_with_retries`),
`src/streams.py` (URL resolution and cache), `src/playlist_fetch.py` and
`src/tui/screens/mixins/playlist_rows.py` (playlist rows), `src/tui/screens/watch_modal.py` (video), `src/sponsorblock.py`. Mirrors under `docs/code/`; decisions in
`docs/decisions/playback.md`; the real thing exercised end to end by `scripts/e2e-local.py` ([../guides/ci.md](../guides/ci.md)).

## Rules that must hold

| Rule | Test |
|---|---|
| Old audio polls cannot publish progress or skip on a new track. | `test_finished_or_failed_audio_rejects_late_progress`, `test_old_poll_does_not_consume_a_new_tracks_skip` |
| Video launch exceptions release resources and Stop discards pending polls. | `test_video_launch_exception_releases_input_conf_and_socket`, `test_a_poll_answering_after_stop_cannot_tick_seek_or_redraw`, `test_a_redraw_waiting_on_the_ui_thread_is_discarded_after_stop` |
| Pause and seek run in key order off the UI thread. A new session drops old queued commands. | `test_transport_keys_run_in_order_off_thread_and_drop_on_stop`, `test_replacing_an_exited_track_discards_its_queued_seek` |
| Stop releases the UI immediately and a late poll stays stopped. | `test_stop_never_waits_for_the_player_on_the_ui_thread`, `test_a_late_poll_does_not_restart_the_bar_after_stop` |
| Launch cancellation and shutdown reap children and release temporary files. | `test_failed_adoption_stops_and_reaps_the_child`, `test_stop_during_spawn_terminates_the_unclaimed_player`, `test_shutdown_reaps_players_that_require_a_kill`, `test_completed_launch_drops_its_temp_file_from_shutdown_cleanup` |
| Unix cleanup leaves other running sessions alone. | `test_audio_and_video_sockets_do_not_collide_between_running_apps`, `test_reap_only_quits_dead_owners_private_sockets` |
| A warmup probe reads one byte, closes its response and signals only its own stream. | `test_probe_reads_just_one_byte_even_if_range_is_ignored`, `test_failed_read_closes_the_response`, `test_replaced_probe_cannot_wake_the_new_stream`, `test_failed_probe_only_sleeps_between_attempts` |
| A late launch, poll or completion of an old track never touches the new one (session counter). | `test_a_stale_launch_failure_does_not_stop_the_newer_track` |
| Stream resolution never uses account cookies. | `test_auth_true_call_sites_are_the_known_list` |
| Video is refused while audio plays. | `test_v_on_a_row_is_refused_while_audio_plays`, `test_a_quality_pick_made_before_audio_started_is_also_refused` |
| Only the managed mpv is started, never one on `PATH`. | `test_a_system_mpv_is_never_used` |
| A track is never both playing and queued. | `test_starting_a_queued_track_takes_it_out_of_the_queue` |

## Limits

- The queue is in memory only. Video-run keys are tested against a headless mpv, not a real video window.

## How to check it

`src/tests/tui/test_audio_controller.py`, `src/tests/tui/test_queue.py`, `src/tests/tui/test_playlist_row_playback.py`, `src/tests/unit/test_run_mpv.py`, `src/tests/integration/test_mpv_ipc.py`.
