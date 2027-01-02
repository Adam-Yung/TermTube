# src/tui/app.py

`TermTubeApp`: the Textual app root. It holds `config` and `cache` for every widget (the cache asks `config.cache_ttl` and `config.incognito` on every use), applies the theme class, pushes `MainScreen`, and
owns startup warmup and shutdown cleanup. It sets `HORIZONTAL_BREAKPOINTS` from `layout.py` so screens carry `-narrow`, `-wide` or `-inspector`. Everything else lives in screens and mixins (`docs/features/architecture.md`).

## Startup (`on_mount`)

1. A background thread asks players left by a crashed instance to quit through their Unix sockets. A slow socket cannot delay the first screen.
2. Theme: any theme except `crimson` becomes a `theme-<name>` CSS class on the app. `crimson` is the base CSS.
3. A daemon thread warms yt-dlp's extractor registry. Cookies are not read here; the first home-feed or subscription fetch extracts them (5 to 15 s on a cold profile).
4. Housekeeping is deferred 60 s with `set_timer` so cache pruning does not compete with the first feed render for disk.

## Shutdown

`action_quit` (`Ctrl+C`) overrides Textual's, which would exit without saving: it runs `MainScreen.action_quit_app` on the main screen in the stack, whatever covers it.

`_atexit_cleanup` (kill every `ProcessRegistry` process, `ytdlp.cancel_all()`, only if `src.ytdlp` was ever imported) runs from both `on_unmount` and `atexit`. It is idempotent,
because a normal quit hits both. `main.py` adds `close_all_sockets` and, through `self.exits` (`shutdown.py.md`), the signal handlers; `on_mount` attaches the running loop to it. Exit paths: `docs/decisions/concurrency.md`.

`on_unmount` then runs housekeeping synchronously if the timer never fired. `_housekeeping_done` makes it run once per process, whichever
path gets there first. Housekeeping pins playlist videos before pruning; failures are logged, never raised. It prunes thumbnails (7 days, 1200), video metadata (3 days, 400), search feeds (14 days, 50), rendered ANSI thumbnails (7 days, 600) and SponsorBlock segment files (past the 24 h TTL, 300).

## Limits

- Tests must patch the exit path and set `browser: none`, or the warmup thread reads the real browser profile.

## Notifications

`notify` is overridden to escape its message (`fmt.escape_markup`): every notice in the app is plain text and many carry video titles with `[brackets]`, which Textual would otherwise parse as markup. Pass `markup=False` to skip the escape. Look: `docs/decisions/ui.md`.

`_store_save_failed` is the `store.set_failure_hook` callback: an error notice when a JSON store cannot write (direct on the UI thread, `call_from_thread` otherwise); cleared in `on_unmount`.

`call_ui` is `call_from_thread` for worker threads that may outlive the app (loaders, the SponsorBlock fetch, channel workers): once the app is closing the call is dropped instead of raising `RuntimeError` on a closed loop.

`_watch_for_stalls` (`--debug` only) arms `src/stall_dump.py` from a 1 s timer and disarms it on unmount.

`action_toggle_incognito` (`Ctrl+N`) flips `config.incognito`, sets the `incognito` class (header and footer tint in `theme.tcss`), retitles
every `AppHeader` on the stack and says so in a notice. The channel and queue pages have no header, so there the tint is the only lasting sign.

The toggle also switches `logger` and `thumbnail` to private; `Cache` reads the flag through its `private` callable.

Exit cleanup calls `thumbnail.discard_private()`.

`on_mount` calls `thumbnail.sweep_private()`.



It also holds `comments`, the session's `CommentStore` (`src/innertube_comments.py`).

`apply_scroll_speed` hands the `scroll_speed` setting to Textual's own scrolling (`wheel.py`), at start and when the setting changes.

Reviewed: 65858fa5 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
