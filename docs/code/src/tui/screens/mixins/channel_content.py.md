# src/tui/screens/mixins/channel_content.py

Loads and pages the channel page's list. `channel_screen.py.md` describes the page and its sources.

- `ch_content` loads the first page, `ch_extend` the next ones. `_content_session` drops results from before a tab, sort or reload.
- `_channel_id` may block (one lookup) and is for workers only; `_known_id` is safe on the UI thread.
- InnerTube first, yt-dlp as fallback for newest videos and playlists. InnerTube rows carry no channel name, so `_label` fills it.
- `_maybe_prefetch` fetches ahead when `ChannelPager.wants_more` says so, never while filtering.
- `_extension_failed` marks the footer with a short text (the typed messages do not fit the narrow list of a playlist page) and returns a waiting user to the last page with the typed message as a hint. Past the last page, `l` asks again.

A fetch that brings nothing ends in `panel.stop_waiting()`; what the list shows then is the panel's decision.
