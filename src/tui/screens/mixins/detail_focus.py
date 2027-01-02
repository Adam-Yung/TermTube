from __future__ import annotations

from textual import work
from textual._context import NoActiveAppError
from textual.css.query import NoMatches
from textual.timer import Timer

from src import logger
from src.entries import Entry
from src.local_files import is_local_id
from src.tui.screens.mixins.comments import CommentsMixin
from src.tui.thumb_loader import load_thumbnail
from src.tui.widgets.detail_panel import DetailPanel
from src.tui.widgets.video_list import VideoListPanel
from src.ui.thumbnail import _thumb_path

FOCUS_DWELL_S = 0.10
THUMB_DWELL_S = 0.15
PREFETCH_DWELL_S = 0.35  # longer than a key repeat, so a held `j` queues no resolve
RERENDER_DEBOUNCE_S = 0.3


def _needs_playlist_header(entry: Entry) -> bool:
    """A playlist (not a Mix, whose rows carry the first video's thumbnail) with no thumbnail: Home rows from yt-dlp.

    Search and channel playlist rows arrive with a thumbnail, so they cost no extra request.
    """
    pid = entry.get("id", "")
    if not entry.get("_is_playlist") or pid.startswith("RD") or entry.get("_header_read"):
        return False
    return not entry.get("thumbnail")


def is_video_row(entry: Entry | None) -> bool:
    """True for a row that is a playable video, not a playlist, channel or folder placeholder."""
    return bool(entry) and not any(entry.get(k) for k in ("_is_playlist", "_is_channel", "_is_folder"))


def _has_details(entry: Entry) -> bool:
    if entry.get("_innertube"):
        return True
    if not entry.get("description"):
        return False
    if is_local_id(entry["id"]):
        return True
    # A flat URL row can carry a snippet and an approximate date.
    return entry.get("_type") != "url" and bool(entry.get("upload_date")) and entry.get("view_count") is not None


class DetailFocusMixin(CommentsMixin):
    """Fills the detail panel for the row under the cursor.

    A cursor move only paints the cheap fields. The metadata fetch and the thumbnail
    start after a short dwell, so holding ``j`` does not fire a request per row. Each
    worker carries a session number; ``_cancel_pending_focus_and_thumb`` bumps them all,
    and a worker whose number is stale drops its result.

    The screen sets ``_LIST_ID`` and ``_DETAIL_ID``, and calls ``_init_detail_focus``
    from ``__init__``.
    """

    _LIST_ID: str
    _DETAIL_ID: str

    def _init_detail_focus(self) -> None:
        self._focus_dwell_timer: Timer | None = None
        self._thumb_dwell_timer: Timer | None = None
        self._prefetch_dwell_timer: Timer | None = None
        self._comments_timer: Timer | None = None
        self._focus_session = 0
        self._thumb_session = 0

    def _detail(self) -> DetailPanel:
        return self.query_one(self._DETAIL_ID, DetailPanel)

    def _worker_start(self) -> None:
        """Hook: a background worker began."""

    def _worker_end(self) -> None:
        """Hook: a background worker finished."""

    def _focus_video(self, entry: Entry) -> None:
        vid = entry.get("id", "")
        detail = self._detail()
        detail.update_basic(entry)
        self._cancel_pending_focus_and_thumb()
        if not vid:
            return
        detail.set_thumbnail_video_id(vid)
        self._schedule_prefetch(vid, entry)
        is_video = not vid.startswith("__")
        if not is_video:  # nothing will fill it: a folder or local playlist placeholder
            detail.set_thumbnail_placeholder()
        elif not _thumb_path(vid).exists():
            detail.set_thumbnail_loading()
        if is_video:
            self._thumb_dwell_timer = self.set_timer(
                THUMB_DWELL_S, lambda: self._kick_thumb(vid, entry)
            )
        if is_video and not entry.get("_is_playlist"):  # a playlist id has no video details to fetch
            self._focus_dwell_timer = self.set_timer(
                FOCUS_DWELL_S, lambda: self._kick_focus(vid, entry)
            )
        elif _needs_playlist_header(entry):
            self._focus_dwell_timer = self.set_timer(
                FOCUS_DWELL_S, lambda: self._kick_playlist(vid, entry)
            )

    def _schedule_prefetch(self, vid: str, entry: Entry) -> None:
        """Resolve a focused video's stream ahead of play. Apart from the details, which a cached row already has."""
        if vid.startswith("__") or is_local_id(vid) or not is_video_row(entry):
            return
        self._prefetch_dwell_timer = self.set_timer(PREFETCH_DWELL_S, lambda: self._kick_prefetch(vid))

    def _kick_prefetch(self, vid: str) -> None:
        from src import streams

        self._prefetch_dwell_timer = None
        if self._detail().current_id == vid:
            streams.request_prefetch(vid, self.app.config)

    def _cancel_pending_focus_and_thumb(self) -> None:
        self._cancel_comments()
        for timer in (self._focus_dwell_timer, self._thumb_dwell_timer, self._prefetch_dwell_timer):
            if timer is not None:
                timer.stop()
        self._focus_dwell_timer = None
        self._thumb_dwell_timer = None
        self._prefetch_dwell_timer = None
        self._focus_session += 1
        self._thumb_session += 1

    def _kick_thumb(self, vid: str, entry: Entry) -> None:
        self._thumb_dwell_timer = None
        detail = self._detail()
        if detail.current_id != vid or not detail.HAS_PICTURE:
            return
        self._thumb_session += 1
        self._thumb_worker(vid, entry, self._thumb_session, detail, detail.thumbnail_cell_size())

    def _kick_playlist(self, vid: str, entry: Entry) -> None:
        self._focus_dwell_timer = None
        if self._detail().current_id != vid:
            return
        self._focus_session += 1
        self._playlist_header_worker(vid, entry, self._focus_session)

    def _kick_focus(self, vid: str, entry: Entry) -> None:
        self._focus_dwell_timer = None
        if self._detail().current_id != vid or _has_details(entry):
            return
        self._focus_session += 1
        worker = self._local_detail_worker if is_local_id(vid) else self._detail_worker
        worker(vid, entry, self._focus_session)

    def on_detail_panel_rerender_requested(self, message: DetailPanel.RerenderRequested) -> None:
        """Re-render the thumbnail after a resize, debounced so a drag does not render per frame."""
        entry = message.entry
        vid = entry.get("id", "")
        if not vid or vid.startswith("__"):
            return
        if self._thumb_dwell_timer:
            self._thumb_dwell_timer.stop()
        self._thumb_dwell_timer = self.set_timer(
            RERENDER_DEBOUNCE_S, lambda: self._kick_thumb(vid, entry)
        )

    def _show_details(self, vid: str, merged: Entry) -> None:
        """Worker threads only: put ``merged`` on the list row and in the detail panel."""
        panel = self.query_one(self._LIST_ID, VideoListPanel)
        self.app.call_from_thread(panel.update_entry_by_id, vid, merged)
        self.app.call_from_thread(self._detail().refresh_metadata, merged)

    @work(thread=True, exclusive=True, group="focus")
    def _detail_worker(self, vid: str, entry: Entry, session: int) -> None:
        from src import innertube

        self._worker_start()
        try:
            meta = innertube.fetch_video_details(vid)
            if session != self._focus_session:
                return
            if meta is None:
                self.app.call_from_thread(self._detail().refresh_metadata, entry)
                return
            merged = {**entry, **{k: v for k, v in meta.items() if v or v == 0}}
            self._show_details(vid, merged)
            self.app.cache.put_video(merged)
        except Exception as exc:
            logger.debug("detail worker %s: %s", vid, exc)
        finally:
            self._worker_end()

    @work(thread=True, exclusive=True, group="focus")
    def _local_detail_worker(self, vid: str, entry: Entry, session: int) -> None:
        """ffprobe a local file row; never the network and no stream prefetch."""
        from src import local_media

        self._worker_start()
        try:
            merged = {**entry, **local_media.details(entry)}
            if session != self._focus_session:
                return
            self._show_details(vid, merged)
        except Exception as exc:
            logger.debug("local details %s: %s", vid, exc)
        finally:
            self._worker_end()

    @work(thread=True, exclusive=True, group="focus")
    def _playlist_header_worker(self, vid: str, entry: Entry, session: int) -> None:
        """A playlist row from Home carries no thumbnail or description: read them from the playlist's own header."""
        from src import innertube

        self._worker_start()
        try:
            info = innertube.fetch_playlist_page(vid).info or {}
            if session != self._focus_session:
                return
            merged = {**entry, "_header_read": True}
            for key, value in (("thumbnail", info.get("thumbnail")), ("description", info.get("description")),
                               ("playlist_count", info.get("video_count"))):
                if value and not merged.get(key):
                    merged[key] = value
            self.app.cache.put_video(merged)
            self._show_details(vid, merged)
            self.app.call_from_thread(self._kick_thumb, vid, merged)
        except Exception as exc:
            logger.debug("playlist header %s: %s", vid, exc)
        finally:
            self._worker_end()

    @work(thread=True, exclusive=True, group="thumb")
    def _thumb_worker(
        self, vid: str, entry: Entry, session: int, detail: DetailPanel, cells: tuple[int, int]
    ) -> None:
        """``detail`` is not read here: a change of look can remove it meanwhile, and a removed widget has no app."""
        try:
            load_thumbnail(
                self.app, detail, vid, entry=entry, cols=cells[0], rows=cells[1],
                is_current=lambda: session == self._thumb_session,
            )
        except (NoMatches, NoActiveAppError):  # the screen was popped or the app is quitting
            return
