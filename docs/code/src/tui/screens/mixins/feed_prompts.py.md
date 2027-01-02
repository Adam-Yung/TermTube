# src/tui/screens/mixins/feed_prompts.py

The dialogs `MainScreen` raises around feeds and startup. `_show_empty_feed_modal` and `_prompt_ytdlp_update` are called from loader threads through `_ui`. The yt-dlp update runs in a plain (non-exclusive) thread worker. `_refresh_account` invalidates the cookie jar so the next load re-reads the browser.

The update can take long enough for the user to change tab, so the feed is reloaded only if it is still the view on screen.

Reviewed: ab643cfa Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
