from __future__ import annotations

from rich.text import Text
from textual import work
from textual.binding import Binding
from textual.widgets import Input

from src import innertube, search_history
from src.tui.screens.prompt_list_modal import PromptListModal
from src.tuning import MIN_SUGGEST_CHARS
from src.tuning import SEARCH_DEBOUNCE_S as _DEBOUNCE_S

_MAX_ROWS = 8


class SearchModal(PromptListModal):
    """Search prompt with a list of earlier queries under it. Returns the query or None.

    Up/Down move through the list, Enter submits the highlighted row (or the typed text when none is
    highlighted), Ctrl+D forgets the highlighted query. Typing narrows the list, and (``search_suggestions``)
    after a 250 ms pause adds suggestions from Google below the matching history rows.
    """

    STRINGS = "search_modal"
    BINDINGS = [
        *PromptListModal.BINDINGS,
        Binding("ctrl+d", "forget", show=False, priority=True),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._local: list[str] = []
        self._remote: list[str] = []
        self._seq = 0
        self._debounce = None

    def _opened(self) -> None:
        self._refresh("")

    def on_input_changed(self, event: Input.Changed) -> None:
        self._schedule_suggestions(event.value.strip())
        self._refresh(event.value)

    def _typed_value(self, typed: str) -> str:
        return typed

    def action_forget(self) -> None:
        if self._selected is None:
            return
        search_history.remove(self._candidates[self._selected])
        self._refresh(self.query_one("#search-input", Input).value)

    def _refresh(self, typed: str) -> None:
        enabled = self.app.config.search_history_enabled
        self._local = search_history.matching(typed)[:_MAX_ROWS] if enabled else []
        self._merge()

    def _merge(self, keep: str | None = None) -> None:
        """History rows first, then suggestions not already listed; ``keep`` stays highlighted if still shown."""
        seen = {t.casefold() for t in self._local}
        extra = [t for t in self._remote if t.casefold() not in seen]
        self._candidates = (self._local + extra)[:_MAX_ROWS]
        self._selected = self._candidates.index(keep) if keep in self._candidates else None
        self._render_rows()

    def _schedule_suggestions(self, typed: str) -> None:
        """Ask for suggestions once typing pauses; any newer keystroke makes an answer in flight stale."""
        self._seq += 1
        if self._debounce is not None:
            self._debounce.stop()
            self._debounce = None
        config = self.app.config
        if config.incognito or not config.search_suggestions_enabled or len(typed) < MIN_SUGGEST_CHARS:
            self._remote = []
            return
        seq = self._seq
        self._debounce = self.set_timer(_DEBOUNCE_S, lambda: self._fetch_suggestions(typed, seq))

    @work(thread=True, exclusive=True, group="suggest")
    def _fetch_suggestions(self, typed: str, seq: int) -> None:
        try:
            found = innertube.fetch_suggestions(typed)
        except Exception:
            return
        self.app.call_from_thread(self._apply_suggestions, seq, found)

    def _apply_suggestions(self, seq: int, found: list[str]) -> None:
        if seq != self._seq or not self.is_attached:
            return
        keep = self._candidates[self._selected] if self._selected is not None else None
        self._remote = found
        self._merge(keep)

    def _row_text(self, index: int, candidate: str) -> Text:
        return Text(("🕐 " if index < len(self._local) else "🔍 ") + candidate)
