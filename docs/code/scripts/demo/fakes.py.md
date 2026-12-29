# scripts/demo/fakes.py

Replacements for every function the app calls to reach YouTube, answered from `catalog.py`. `install` sets them on the
modules the app calls through (`ytdlp`, `innertube`, `innertube_comments`, `streams`, `sponsorblock`, `cookies`, and `feed_loader.resolve_browser`).

- Each fake accepts the real function's arguments and ignores the ones it does not need, so the app's code around it runs unchanged.
- `install(put=...)`: the stage uses plain `setattr`; tests pass `monkeypatch.setattr` so the replacements end with the test.
- Playback gets a silent WAV as long as the video (`write_silence`, 2 kHz 8-bit mono), made on first play, so the real mpv plays
  it and the player bar shows the real duration. mpv is silent anyway (`ao=null`).
- `resolve_browser` answers a browser name only so Home and Subscriptions load; no cookie is ever read, because every function
  that would use one is replaced.
- `webbrowser.open` (the `b` key) does nothing: it would open the viewer's real browser on a made-up youtube.com link.

`fetch_more` has a fake too: a second and last page of the same invented comments.
