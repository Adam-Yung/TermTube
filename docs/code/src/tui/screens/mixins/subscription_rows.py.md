# src/tui/screens/mixins/subscription_rows.py

Detail panel content for a channel row. The avatar (`ch_thumb`) draws into the shared detail panel, so `MainScreen._cancel_pending_focus_and_thumb` bumps `_avatar_session` as well. `ch_focus` fetches channel info only when the row lacks a description or a thumbnail URL, and its result is dropped if the cursor moved.

- `_avatar_worker` swallows `NoMatches` and `NoActiveAppError`: the app can quit while the picture loads.

Reviewed: 1b8677bb

`_start_avatar` reads the panel and its size on the UI thread, like `detail_focus._kick_thumb`: a change of look can remove the panel meanwhile.

No avatar is loaded for a detail panel without a picture (Modern shows it on the card).
