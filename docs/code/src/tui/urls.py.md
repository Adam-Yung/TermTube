# src/tui/urls.py

YouTube page URLs, so the players and row actions agree without importing a screen mixin.

- `playback_target` is what either player may give mpv: the file on disk, else the page URL, else None. None means a local file whose path
  was lost; without that, mpv's yt-dlp hook would look the id up on YouTube.
- `watch_url` raises for a local id, so a caller that forgets the check fails instead of leaking it.
