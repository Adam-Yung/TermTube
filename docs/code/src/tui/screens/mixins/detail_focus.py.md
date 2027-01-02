# src/tui/screens/mixins/detail_focus.py

Fills the detail panel for the row under the cursor, without a request per row while the user holds `j`. Decisions: `docs/decisions/thumbnails.md`, `docs/decisions/concurrency.md`.

## Flow

`_focus_video(entry)`:
1. `DetailPanel.update_basic` paints title/channel/stats from the cached entry at once.
2. `_cancel_pending_focus_and_thumb` stops the dwell timers and bumps the session counters.
3. The thumbnail timer fires after 150 ms (`THUMB_DWELL_S`), the metadata timer after 100 ms (`FOCUS_DWELL_S`). Each re-checks `detail.current_id == vid` and starts its worker with a fresh session number.
4. A YouTube video row also takes the prefetch timer, 350 ms (`PREFETCH_DWELL_S`, longer than a key repeat), which hands the id to `streams.request_prefetch`. It is separate from the metadata timer because that one is skipped for a row that already has full details, and such rows were never prefetched.

`is_video_row` (no playlist, channel or folder marker) is shared with the play keys in `item_actions`.

Placeholder ids (`__playlist__...`) get no timers and no workers.

A playlist row (not a Mix, whose row carries its first video's thumbnail) that has no thumbnail takes the `FOCUS_DWELL_S` timer too, but `_kick_playlist` starts `_playlist_header_worker` (group `focus`, one `browse` request) instead of a video-details fetch. yt-dlp's Home rows for playlists carry neither; the worker merges the header's thumbnail, description and video count into the row, caches it, marks it `_header_read` (so it is read once) and re-kicks the thumbnail.

## Session counters

| Counter | Guards | Bumped by |
|---|---|---|
| `_focus_session` | `_detail_worker` (group `focus`) | every cursor move; `_kick_focus` |
| `_thumb_session` | `_thumb_worker` (group `thumb`) | every cursor move; `_kick_thumb` |

A worker captures its number at start and passes `is_current=lambda: session == self._thumb_session` to `load_thumbnail`, which checks it after each slow step (download, render). A cursor move bumps the counter, so a result for a row the user has left is dropped, even though the thread cannot be killed (`exclusive=True` cancels the worker object, not a blocking network call).

The counters are bumped twice per row on purpose: once on cursor move (cancel everything pending), once in `_kick_*` (identify this worker). Do not remove the second bump: a re-render after a resize starts a new worker for the same row and must cancel the old one.

The detail panel and its thumbnail size are read on the UI thread and handed to the worker: a change of look can remove the panel while the worker runs, and a removed widget has no app to ask.

`MainScreen` adds a third counter, `_avatar_session`, for subscription avatars (see `docs/code/src/tui/screens/main_screen.py.md`). `ChannelScreen` keeps its channel-info avatar on `_info_avatar_session`, which a cursor move never touches. The info panel avatar does not change with the cursor; sharing the cursor-bumped counter would cancel it the first time the user moves the cursor while it loads (the cross-worker cancellation race fixed in ccebfaa).

## Worker groups (all `thread=True, exclusive=True`)

| Group | Worker | Notes |
|---|---|---|
| `focus` | `_detail_worker` | InnerTube metadata (`innertube.fetch_video_details`), merged into the entry, shown before the cache write. Flat snippets still need a lookup. A player reply marks the row complete even without a description. A failed request ends the loading state and leaves the row retryable. |
| `thumb` | `_thumb_worker` | `thumb_loader.load_thumbnail`, entry-based (local sidecar, cache, then network). |

`_worker_start`/`_worker_end` are hooks; `MainScreen` implements them to drive the header spinner. `ChannelScreen` does not show a spinner.

## Messages

`DetailPanel.RerenderRequested` (resize, screen resume) is handled here: the thumbnail restarts after a 300 ms debounce, sharing `_thumb_dwell_timer` with the cursor path so a resize drag and a cursor move cancel each other.

- A local file id gets `_local_detail_worker` (ffprobe through `local_media.details`) instead of the InnerTube worker and takes no prefetch timer. Same `focus` group and session, so it is cancelled the same way.

- A placeholder id (`__…`: folder rows, local playlist rows) shows the thumbnail placeholder at once; no worker would ever replace a "Loading" state there.



Modern cards already own their images. Focus skips the detail thumbnail widget, cache lookup and timer when `HAS_PICTURE` is false. Complete rows skip the metadata timer too. An exception during lookup clears the loading message just like an empty response.

Comments are `CommentsMixin`'s (`comments.py`), a base of this mixin, so that cancelling a row's work cancels theirs.

The UI checks the session again when it accepts the reply. One callback updates both widgets, so a second visit to the same id cannot receive the previous visit’s result.

Reviewed: 28a34534 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
