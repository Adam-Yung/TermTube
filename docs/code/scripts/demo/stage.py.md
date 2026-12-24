# scripts/demo/stage.py

The real TermTube on a fictional YouTube: what the demo recordings and screenshots show. Run with the checkout's venv:
`.venv/bin/python scripts/demo/stage.py [--theme amber]`. Feature: [showcase](../../../features/showcase.md).

## What it does

1. `prepare` makes a private config, cache, IPC directory, Library folders and an `mpv.conf` with `ao=null` and `ytdl=no`
   (mpv's yt-dlp hook runs in its own process, outside the socket guard, so mpv must never be able to fetch a URL), and points
   `XDG_CONFIG_HOME`, `XDG_RUNTIME_DIR`, `TERMTUBE_CACHE_DIR` and `MPV_HOME` at them. `src` reads these at import, so nothing
   from `src` is imported before this (the same order as `scripts/e2e-local.py`).
2. `guard_network` replaces `socket.getaddrinfo` so only this machine resolves (the tests' guard in `src/tests/conftest.py`), and sets `no_proxy=*`: a configured
   proxy would otherwise resolve names on the stage's behalf.
   A seam the fakes miss then fails as if offline instead of fetching something real. It repeats the tests' guard rather than
   sharing it: the stage must not import test code, and a module in `src` used only by tests and this script would be dead
   code in the app.
3. `check_private` refuses to go on if any store path resolved outside the work dir: that would mean `src` was imported before
   `prepare`, and seeding would overwrite the owner's real history and playlists.
4. Seeds pixel-art thumbnails into the thumbnail cache (`ensure_thumb_jpeg` reads the cache first), a Library of silent audio files
   and sparse video files with `.info.json` sidecars, `history.json`, local playlists and search history.
5. `fakes.install` replaces the network functions, then the app starts through `src.main.main()`, the same entry point as `termtube`.

## Notes

- The working directory is changed to the fictional audio folder before start: the Local tab lists where TermTube was launched,
  and from the checkout it would show the owner's home path.
- Without `--workdir` everything lives in a temporary directory removed on exit.
- macOS and Linux only (the private directories use the XDG variables; Windows reads `APPDATA`).
- Starting it stops any other TermTube's mpv, like every TermTube start (`plat.reap_orphans`).
