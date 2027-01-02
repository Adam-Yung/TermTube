from __future__ import annotations

import os
from pathlib import Path

from rich.markup import escape
from rich.text import Text
from textual import work
from textual.widgets import Input, Static
from textual.worker import get_current_worker

from src import local_files
from src.path_match import Hit, PathIndex, Result
from src.strings import text
from src.tui.screens.prompt_list_modal import PromptListModal
from src.tuning import LOCAL_REMATCH_S

_MAX_ROWS = 8
_ROW_WIDTH = 52


def _icon(path: str, is_folder: bool) -> str:
    if is_folder:
        return "📁 "
    return "🎬 " if os.path.splitext(path)[1].lower() in local_files.VIDEO_EXTS else "🎵 "


def _highlighted(label: str, positions: tuple[int, ...]) -> Text:
    """``label`` with the matched letters bold; the front is cut with an ellipsis to fit one row."""
    shift = max(0, len(label) - _ROW_WIDTH)
    row = Text(("…" if shift else "") + label[shift:])
    for p in positions:
        if p >= shift:
            row.stylize("bold", p - shift + (1 if shift else 0), p - shift + 1 + (1 if shift else 0))
    return row


class LocalSearchModal(PromptListModal):
    """Fuzzy search of the folders and media files under ``root``. Returns the absolute path picked, or None.

    A thread walks the tree and feeds the index in batches while you type; another thread ranks the index for
    the current query. Nothing here touches the network.
    """

    STRINGS = "local_search_modal"

    def __init__(self, root: Path, show_hidden: bool) -> None:
        super().__init__()
        self._root = root
        self._show_hidden = show_hidden
        self._index = PathIndex()
        self._where: list[tuple[str, bool]] = []
        self._seq = 0
        self._query = ""
        self._shown_query = ""
        self._narrow: tuple[str, list[int], int] | None = None
        self._hits: list[Hit] = []
        self._walk_done = False
        self._capped = False
        self._rematch = None

    def _opened(self) -> None:
        self._walk()
        self._match()

    def _typed_value(self, typed: str) -> str:
        return self._candidates[0] if self._candidates else ""

    def _submitted_value(self, typed: str) -> str:
        """Enter before the ranking of the last keystroke arrived ranks now, so it never picks from an older query."""
        if self._shown_query != self._query:
            self._seq += 1
            self._selected = None
            total = len(self._index.paths)
            self._apply(self._seq, self._query, total, self._index.rank(self._query, _MAX_ROWS, upto=total))
        return super()._submitted_value(typed)

    def on_input_changed(self, event: Input.Changed) -> None:
        self._query = event.value.strip()
        self._match()

    @work(thread=True, exclusive=True, group="local_walk")
    def _walk(self) -> None:
        worker = get_current_worker()
        capped = local_files.walk(
            self._root, self._show_hidden, cancelled=lambda: worker.is_cancelled,
            on_batch=lambda rows: self.app.call_from_thread(self._add_rows, rows),
        )
        if not worker.is_cancelled:
            self.app.call_from_thread(self._walk_finished, capped)

    def _add_rows(self, rows: list[local_files.WalkRow]) -> None:
        if not self.is_attached:
            return
        self._index.extend([rel for rel, _path, _folder in rows])
        self._where.extend((path, folder) for _rel, path, folder in rows)
        if self._rematch is None:
            self._rematch = self.set_timer(LOCAL_REMATCH_S, self._rematch_now)
        self._status()

    def _rematch_now(self) -> None:
        self._rematch = None
        self._match()

    def _walk_finished(self, capped: bool) -> None:
        if not self.is_attached:
            return
        self._walk_done = True
        self._capped = capped
        self._status()

    def _match(self) -> None:
        """Rank for the current query: from the earlier matches when the query only grew and no rows came since."""
        self._seq += 1
        total = len(self._index.paths)
        within = None
        previous = self._narrow
        if previous and self._query.startswith(previous[0]) and previous[2] == total and previous[0]:
            within = previous[1]
        self._rank(self._seq, self._query, total, within)

    @work(thread=True, exclusive=True, group="local_match")
    def _rank(self, seq: int, query: str, total: int, within: list[int] | None) -> None:
        result = self._index.rank(query, _MAX_ROWS, within, total)
        self.app.call_from_thread(self._apply, seq, query, total, result)

    def _apply(self, seq: int, query: str, total: int, result: Result) -> None:
        if seq != self._seq or not self.is_attached:
            return
        keep = self._candidates[self._selected] if self._selected is not None else None
        self._hits = result.hits
        self._candidates = [self._where[h.index][0] for h in result.hits]
        self._selected = self._candidates.index(keep) if keep in self._candidates else None
        self._narrow = (query, result.matched, total)
        self._shown_query = query
        self._render_rows()
        self._status()

    def _row_text(self, index: int, candidate: str) -> Text:
        hit = self._hits[index]
        folder = self._where[hit.index][1]
        label = self._index.paths[hit.index] + ("/" if folder else "")
        return Text(_icon(candidate, folder)) + _highlighted(label, hit.positions)

    def _status(self) -> None:
        count = len(self._index.paths)
        if not self._walk_done:
            line = text("local_search_modal.indexing", count=count)
        else:
            line = text("local_search_modal.capped" if self._capped else "local_search_modal.done", count=count)
        if self._query and self._shown_query == self._query and not self._candidates:
            line += "  ·  " + text("local_search_modal.empty")
        hint = text("local_search_modal.hint")
        self.query_one("#search-hint", Static).update(f"[dim]{escape(line)}[/dim]\n{hint}")
