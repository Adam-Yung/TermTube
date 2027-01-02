# src/main.py

Entry point (`termtube` and `python src/main.py`). Order of operations matters and is the reason most code here exists.

## Startup order

1. Put the project root on `sys.path` and prepend the managed deps bin to `PATH` (so `shutil.which` and yt-dlp find our deno, ffmpeg and mpv first). Done at import time with `plat.get_deps_bin()` (light; `src.bootstrap` imports urllib, tarfile and zipfile and stays out of cold start).
2. Parse args. `-h` exits before any setup. `add_help=False` because the help screen is custom. `--debug` takes an optional level, so a word after it must be a level: `--debug DIR` is an error that lists them.
3. `logger.setup` (nothing is written without `--debug`; see [docs/decisions/logging.md](../../decisions/logging.md)).
4. `--version`, `--doctor`, `--update`, `--new-window` exit here, before the dependency check, so a broken install can still diagnose and update itself. The Windows file migration runs after them: `--doctor` writes nothing.
5. Dependency check, config.
6. `textual_image.widget` is imported (through `importlib`, for its side effect only) before Textual starts. It probes the terminal for sixel/TGP support and cell size at import; the probe fails once Textual's I/O threads are running, and images then render wrong or not at all.
7. No terminal on stdin and stdout (a launcher that ran `termtube` bare, as macOS app bundles from before v1.0.0 did): one line on stderr, exit 1. Textual would otherwise read end-of-file forever at 100% CPU, and on macOS that headless process holds the app's identity, so every later click on TermTube.app does nothing.
8. Create the app, register cleanup, `app.run()`. Importing or constructing the app can raise `PermissionError`: `player.py` resolves the IPC socket path at import and `plat.private_dir` refuses a symlink, a non-directory or a foreign owner. `main` prints one plain line naming the directory and an `ls -ld` hint on stderr and exits 1; no traceback.

## Cleanup

`_emergency_cleanup` (atexit; each step is isolated from the others' failures) kills everything in `ProcessRegistry`, closes mpv sockets and cancels yt-dlp work. It looks `src.ytdlp` up in `sys.modules` instead of importing it: `yt_dlp` costs about 170 ms to import and used to load on the main thread before the UI started. The module is first imported by the warmup thread in `TermTubeApp.on_mount`; if it never loaded, there is nothing to cancel.

SIGTERM and SIGHUP go to `shutdown.ExitRequest` (`shutdown.py.md`), which quits the app normally. `_final_cleanup` is its forced path: the same cleanup, then `store.flush_all`, because `os._exit` skips `atexit`. Exit paths are listed in [docs/decisions/concurrency.md](../../decisions/concurrency.md). SIGINT is Textual's. Windows has no SIGHUP, so only `atexit` runs there.

## Quirks and limits

- The help screen shows `plat.get_config_dir()`, so it names the file the app reads when `XDG_CONFIG_HOME` is set.
- `VERSION` is read at import; a missing file fails startup.
- `--update` exits 1 when any update step failed.
- `--uninstall` appears in the help screen only: the `termtube` / `termtube.cmd` launchers handle it before Python starts.
- `_migrate_legacy_windows_paths` moves `history.json` and `playlists.json` from `~/.config/TermTube` to `%APPDATA%\TermTube`; older Windows builds wrote to the wrong place. Safe to delete once no such installs remain.

- `main()` calls `local_files.capture_launch_dir()` before anything else, so the Local tab opens in the folder TermTube was started from. A `DIR` argument replaces it and starts on that tab; a folder that cannot be listed exits 1 with one line before anything else runs.

`_emergency_cleanup` also discards incognito thumbnails.

`--new-window` hands `terminals.open_window` only absolute paths. Without a `DIR` it passes the hidden `--cwd`, so the new window's Local tab lists the caller's folder while it still starts on Home. The window's arguments arrive packed, hence `terminals.unpack_args` before parsing.

Reviewed: 6ac76bee Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
