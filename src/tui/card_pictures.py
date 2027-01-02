"""Which card pictures to load, in what order, and the ones made so far. Drawing them is ``card_art``."""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import Callable, Iterable
from functools import partial
from typing import NamedTuple

from textual.app import App
from textual.timer import Timer
from textual.widget import Widget
from textual.worker import get_current_worker

from src import logger
from src.entries import Entry
from src.tui.card_art import Art, kitty_delete, make_art
from src.tui.widgets.thumbnail_widget import pixel_images_enabled, pixel_protocol
from src.ui import thumbnail

LANES = 4
"""Pictures fetched and drawn at the same time."""
FETCH_DWELL_S = 0.15
"""A page is looked at this long before its missing pictures are asked for, so paging through fetches nothing."""
_MIN_KEPT = 96
_KEPT_ROUNDS = 3
"""Pictures kept: as many as this times what one page and the next one need."""


class Key(NamedTuple):
    """One picture at one size, in cells."""

    vid: str
    cols: int
    rows: int
    cut: int = 0
    """Rows that show of a sixel the window cuts off; 0 for a whole picture."""


class Job(NamedTuple):
    key: Key
    entry: Entry


class PictureQueue:
    """The pictures still to make, first come first served, shared by the lanes.

    Two lanes never work on one id at once: they would fetch the same file twice. ``take`` also ends a lane, under the
    lock that ``open_lanes`` counts them with, so that no job is left behind by a lane that is just leaving.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: OrderedDict[Key, Job] = OrderedDict()
        self._busy: set[str] = set()
        self._lanes = 0

    def replace(self, jobs: Iterable[Job]) -> None:
        """Forget what is waiting and wait for these instead. What a lane has begun it finishes."""
        with self._lock:
            self._jobs = OrderedDict((job.key, job) for job in jobs)

    def add(self, jobs: Iterable[Job]) -> None:
        with self._lock:
            self._jobs.update((job.key, job) for job in jobs)

    def discard(self, key: Key) -> None:
        with self._lock:
            self._jobs.pop(key, None)

    def open_lanes(self, limit: int) -> int:
        """How many more lanes to start for the jobs waiting, counted as started."""
        with self._lock:
            extra = max(0, min(limit, self._lanes + len(self._jobs)) - self._lanes)
            self._lanes += extra
            return extra

    def take(self, done: Key | None = None, *, leave: bool = False) -> Job | None:
        """The next job once ``done`` is finished; None when there is none for this lane, which then ends."""
        with self._lock:
            if done:
                self._busy.discard(done.vid)
            job = None if leave else next((j for j in self._jobs.values() if j.key.vid not in self._busy), None)
            if job is None:
                self._lanes -= 1
                return None
            del self._jobs[job.key]
            self._busy.add(job.key.vid)
            return job


class CardPictures:
    """The pictures of one list panel: made in worker threads, kept for a few pages, and freed in the terminal."""

    def __init__(self, panel: Widget, on_ready: Callable[[str], None]) -> None:
        self._panel = panel
        self._on_ready = on_ready
        self._queue = PictureQueue()
        self._made: OrderedDict[Key, Art | None] = OrderedDict()
        self._wanted: dict[Key, Job] = {}
        self._dwell: Timer | None = None
        self._protocol = ""
        self._app: App | None = None

    def protocol_now(self) -> str:
        """The terminal protocol pictures are made for; empty for half blocks."""
        return pixel_protocol() if pixel_images_enabled(self._panel.app.config) else ""

    def get(self, key: Key) -> Art | None:
        return self._made.get(key)

    def has_none(self, key: Key) -> bool:
        """True once it is known that there is no picture to show."""
        return key in self._made and self._made[key] is None

    def want(self, jobs: list[Job]) -> None:
        """These pictures, the most urgent first, and no others: pictures on disk now, the rest after a dwell."""
        self._app = self._panel.app
        protocol = self.protocol_now()
        if protocol != self._protocol:
            self.clear()
            self._protocol = protocol
        if jobs == list(self._wanted.values()):
            return
        self._wanted = {job.key: job for job in jobs}
        for key in self._wanted:
            if key in self._made:
                self._made.move_to_end(key)
        missing = [job for job in jobs if job.key not in self._made]
        self._queue.replace([job for job in missing if thumbnail.has_card_picture(job.key.vid)])
        self._start_lanes()
        if self._dwell:
            self._dwell.stop()
        self._dwell = self._panel.set_timer(FETCH_DWELL_S, self._want_the_rest) if missing else None

    def _want_the_rest(self) -> None:
        self._dwell = None
        self._queue.add(job for key, job in self._wanted.items() if key not in self._made)
        self._start_lanes()

    def _start_lanes(self) -> None:
        for _ in range(self._queue.open_lanes(LANES)):
            self._panel.run_worker(
                partial(self._lane, self._app, self._protocol), thread=True, group="card-pictures", exit_on_error=False
            )

    def _lane(self, app: App, protocol: str) -> None:
        """One worker thread: makes one waiting picture after the other until there is none."""
        worker = get_current_worker()
        job = self._queue.take(leave=worker.is_cancelled)
        while job:
            art = None
            try:
                art = self._make(app, protocol, job)
            except Exception as exc:
                logger.debug("card picture %s: %s", job.key.vid, exc)
            app.call_ui(self._ready, job, art, protocol)
            job = self._queue.take(job.key, leave=worker.is_cancelled)

    def _make(self, app: App, protocol: str, job: Job) -> Art | None:
        vid, cols, rows, cut = job.key
        path = thumbnail.card_picture(vid, job.entry, insecure=app.config.insecure_thumbnails)
        if path is None:
            return None
        return make_art(
            path, cols, rows, protocol=protocol, whole=bool(job.entry.get("_is_channel")),
            write=partial(_send, app), cut=cut,
        )

    def _ready(self, job: Job, art: Art | None, protocol: str) -> None:
        """Keep the picture, unless the page, the size or the look changed while it was made."""
        key = job.key
        wanted = self._wanted.get(key)
        if wanted is None or protocol != self._protocol or not self._panel.is_attached:
            self._free(art)
            return
        if art is None and wanted.entry.get("thumbnail") != job.entry.get("thumbnail"):
            self._queue.add([wanted])
            return
        # A dwell or a scroll can have queued this same picture while it was being made.
        self._queue.discard(key)
        self._free(self._made.pop(key, None))
        self._made[key] = art
        while len(self._made) > max(_MIN_KEPT, _KEPT_ROUNDS * len(self._wanted)):
            self._free(self._made.popitem(last=False)[1])
        self._on_ready(key.vid)

    def try_again(self, vid: str) -> None:
        """This row has another picture address now: forget that there was no picture."""
        for key in [key for key, art in self._made.items() if key.vid == vid and art is None]:
            del self._made[key]
            if key in self._wanted:
                self._queue.add([self._wanted[key]])
        self._start_lanes()

    def forget_failures(self) -> None:
        """The rows are loaded anew, perhaps because the network is back: ask again for what was missing."""
        for key in [key for key, art in self._made.items() if art is None]:
            del self._made[key]

    def update_entry(self, entry: Entry) -> None:
        """The row was enriched: later work on its picture reads the new entry."""
        vid = entry.get("id", "")
        self._wanted.update((key, Job(key, entry)) for key in list(self._wanted) if key.vid == vid)

    def clear(self) -> None:
        """Drop everything, also in the terminal, and what is waiting."""
        self._queue.replace([])
        self._wanted = {}
        for art in self._made.values():
            self._free(art)
        self._made.clear()

    def _free(self, art: Art | None) -> None:
        if art and art.kitty_id:
            _send(self._app, kitty_delete(art.kitty_id))


def _send(app: App, message: str) -> None:
    """Write to the terminal in order with the frames. The driver queues it, so a slow terminal holds up a worker."""
    driver = app._driver
    if driver is not None:
        driver.write(message)

