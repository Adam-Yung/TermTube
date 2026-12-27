# src/tui/screens/mixins/channel_header.py

The channel page's left column and breadcrumb. `channel_screen.py.md` describes the page.

- `ch_info` worker fetches channel info; `ch_thumb` loads the avatar at the size `ChannelInfoPanel.avatar_cell_size` gives. The avatar has its own counter (`_info_avatar_session`), bumped only by `_apply_info`: it does not change with the cursor.
- A playlist page builds the same column from the playlist's header (`playlist_panel_info`) and remembers the owner for `o`.
- The avatar widget id comes from the channel or uploader id; without one the URL is sanitised, because the id names a cache file.

- `_avatar_worker` swallows `NoMatches` and `NoActiveAppError`: the page can close while the picture loads.

Reviewed: acb0e6ba

`_avatar_worker` is given the size in cells. Reading it in the worker made Textual lay the page out in that thread, where creating a scrollbar fails and closed the app.
