# scripts/demo/catalog.py

The fictional content of the demo: eight channels, 32 videos, history records, local playlists, Library files and
SponsorBlock segments, and invented comments. Plain data plus small functions that shape it like the app's sources return it
(`videos`, `channels`, `channel_info`, `search`, `history`).

- Ids are `demo` + seven hex characters of a hash: eleven characters like a YouTube id, stable between runs, never a real one
  (a test checks this).
- Upload dates and history times are relative to now, so "3d ago" and the day headers stay believable whenever it is recorded.
- Each video carries `_scene`, the pixel-art scene of its channel (`pixelart.py`); the app ignores underscore keys it does not know.
