"""TermTubeApp: Textual app root. Owns config, cache and process cleanup."""

from __future__ import annotations

import asyncio
import atexit
import sys
import threading
from functools import partial
from pathlib import Path

from textual.app import App

from src import logger, stall_dump, store
from src.cache import Cache
from src.config import Config
from src.innertube_comments import CommentStore
from src.strings import text
from src.tui import keymap
from src.tui.audio_controller import AudioController
from src.tui.fmt import escape_markup
from src.tui.layout import HORIZONTAL_BREAKPOINTS
from src.tui.wheel import LINES_PER_EVENT
from src.tui.widgets.app_header import AppHeader
from src.tuning import HOUSEKEEPING_DELAY_S, KILL_TIMEOUT_S, NOTICE_ERROR_S, NOTICE_RESULT_S, TICK_S
from src.ui import thumbnail


class TermTubeApp(App, inherit_bindings=False):
    """`config` and `cache` live here so widgets reach them as `self.app.config` / `self.app.cache`."""

    TITLE = "TermTube"
    CSS_PATH = Path(__file__).parent / "theme.tcss"
    ENABLE_COMMAND_PALETTE = False
    # Not inheriting drops Textual's Ctrl+Q quit and its Ctrl+C "press Ctrl+Q" hint, so Ctrl+C is the one quit key.
    BINDINGS = keymap.APP
    HORIZONTAL_BREAKPOINTS = HORIZONTAL_BREAKPOINTS

    def __init__(self, config: Config) -> None:
        super().__init__()
        self.config = config
        self.cache = Cache(config.cache_ttl, private=lambda: config.incognito)
        self.comments = CommentStore()
        self._housekeeping_done = threading.Event()
        self.audio = AudioController(self)
        self._stall_file = None
        self.exits = None  # set by main(): how signals and a lost terminal end the app
        atexit.register(self._atexit_cleanup)

    def notify(self, message, *, title="", severity="information", timeout=None, markup=True) -> None:
        """Textual's ``notify`` with text escaped: our notices are plain, and titles contain ``[brackets]``."""
        super().notify(
            escape_markup(message) if markup else message,
            title=title, severity=severity, timeout=timeout, markup=markup,
        )

    def on_mount(self) -> None:
        from src.plat import reap_orphans
        threading.Thread(target=reap_orphans, daemon=True, name="orphan-cleanup").start()

        thumbnail.sweep_private()
        self.apply_scroll_speed()

        theme = self.config.theme
        logger.debug("App mounting (theme=%s)", theme)
        if theme != "crimson":
            self.add_class(f"theme-{theme}")

        store.set_failure_hook(self._store_save_failed)
        if self.exits:
            self.exits.attach(asyncio.get_running_loop())
        self._watch_for_stalls()
        threading.Thread(target=self._warmup_ytdlp, daemon=True).start()
        self.set_timer(HOUSEKEEPING_DELAY_S, self._launch_housekeeping)

        from src.tui.screens.main_screen import MainScreen

        self.push_screen(MainScreen())

    def apply_scroll_speed(self) -> None:
        self.scroll_sensitivity_y = LINES_PER_EVENT[self.config.scroll_speed]

    def _watch_for_stalls(self) -> None:
        """--debug only: the UI timer keeps pushing the dump back, so it fires only when the UI stops running."""
        self._stall_file = stall_dump.open_dump_file()
        if self._stall_file:
            stall_dump.arm(self._stall_file)
            self.set_interval(TICK_S, partial(stall_dump.arm, self._stall_file))

    def _store_save_failed(self, message: str) -> None:
        """Tell the user from whichever thread the failing save ran on."""
        if threading.get_ident() == self._thread_id:
            self.notify(message, severity="error", timeout=NOTICE_ERROR_S)
        else:
            self.call_from_thread(self.notify, message, severity="error", timeout=NOTICE_ERROR_S)

    def call_ui(self, fn, *args, **kwargs):
        """``call_from_thread`` for a worker thread that may outlive the app: once it is closing the call is dropped.

        A closed loop would raise ``RuntimeError`` in the thread and leave the callback coroutine unawaited.
        """
        if not self.is_running:
            return None
        try:
            return self.call_from_thread(fn, *args, **kwargs)
        except RuntimeError:
            if self.is_running:
                raise
            return None

    def on_unmount(self) -> None:
        store.set_failure_hook(None)
        if self._stall_file:
            stall_dump.disarm(self._stall_file)
        self._atexit_cleanup()
        if not self._housekeeping_done.is_set():
            self._run_housekeeping()

    async def action_quit(self) -> None:
        """``Ctrl+C`` from any screen or dialog quits through the main screen, which saves and stops first."""
        from src.tui.screens.main_screen import MainScreen

        main = next((s for s in self.screen_stack if isinstance(s, MainScreen)), None)
        if main:
            main.action_quit_app()
        else:
            self.exit()

    def action_toggle_incognito(self) -> None:
        """``Ctrl+N``: stop recording what is watched and searched, or start again. Never saved to the config."""
        on = self.config.incognito = not self.config.incognito
        self.set_class(on, "incognito")
        logger.info("incognito %s", "on" if on else "off")
        logger.set_private(on)
        thumbnail.set_private(on)
        for screen in self.screen_stack:
            for header in screen.query(AppHeader):
                header.set_incognito(on)
        self.notify(text("app.incognito_on" if on else "app.incognito_off"), timeout=NOTICE_RESULT_S)

    @staticmethod
    def _warmup_ytdlp() -> None:
        try:
            from src.ytdlp import warmup
            warmup()
        except Exception:
            pass

    def _launch_housekeeping(self) -> None:
        if self._housekeeping_done.is_set():
            return
        threading.Thread(target=self._run_housekeeping, daemon=True).start()

    def _run_housekeeping(self) -> None:
        if self._housekeeping_done.is_set():
            return
        self._housekeeping_done.set()
        try:
            logger.debug("Housekeeping: pruning thumbnails + video JSON + rendered cache")
            self.cache.pin_all_playlist_videos()
            self.cache.prune_old_thumbnails()
            self.cache.prune_old_videos(max_age_days=3, max_count=400)
            self.cache.prune_old_searches()
            from src import sponsorblock

            sponsorblock.prune_cache()
            try:
                thumbnail.prune_old_rendered(max_age_days=7, max_count=600)
            except Exception:
                pass
        except Exception as exc:
            logger.exception("Housekeeping failed: %s", exc)

    @staticmethod
    def _atexit_cleanup() -> None:
        """Kill tracked subprocesses and cancel yt-dlp work. Idempotent; shared by `on_unmount` and `atexit`."""
        thumbnail.discard_private()
        try:
            from src.plat import ProcessRegistry
            ProcessRegistry.get().kill_all(timeout=KILL_TIMEOUT_S)
        except Exception:
            pass
        try:
            ytdlp = sys.modules.get("src.ytdlp")
            if ytdlp:
                ytdlp.cancel_all()
        except Exception:
            pass
