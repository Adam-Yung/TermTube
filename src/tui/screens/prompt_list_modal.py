from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from src.strings import text


class PromptListModal(ModalScreen[str | None]):
    """An input with a list of up to eight rows under it. Dismisses the picked value, or None.

    A subclass names its strings group (``title``, ``placeholder``, ``hint`` keys), fills ``_candidates`` (the
    values it can return) and says how each row looks (``_row_text``: a ``Text``, so a file name is never parsed as
    markup) and what Enter returns when no row is highlighted (``_typed_value``). Up and Down move the highlight,
    Esc cancels.
    """

    STRINGS = ""
    BINDINGS = [
        Binding("escape", "dismiss_none", "Cancel", show=False),
        Binding("down", "move(1)", show=False),
        Binding("up", "move(-1)", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._candidates: list[str] = []
        self._selected: int | None = None

    def compose(self) -> ComposeResult:
        with Vertical(id="search-dialog", classes="dialog"):
            yield Static(text(f"{self.STRINGS}.title"), id="search-title", markup=True)
            yield Input(placeholder=text(f"{self.STRINGS}.placeholder"), id="search-input")
            yield Static("", id="search-suggestions", markup=True)
            yield Static(text(f"{self.STRINGS}.hint"), id="search-hint", markup=True)

    def on_mount(self) -> None:
        self.query_one("#search-input", Input).focus()
        self._opened()

    def _opened(self) -> None:
        """Fill the first rows; the input is focused."""
        raise NotImplementedError

    def _typed_value(self, typed: str) -> str:
        """What Enter returns when no row is highlighted."""
        raise NotImplementedError

    def _row_text(self, index: int, candidate: str) -> Text:
        """The row's text, without its highlight."""
        raise NotImplementedError

    def _submitted_value(self, typed: str) -> str:
        if self._selected is not None:
            return self._candidates[self._selected]
        return self._typed_value(typed)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(self._submitted_value(event.value.strip()) or None)

    def action_dismiss_none(self) -> None:
        self.dismiss(None)

    def action_move(self, step: int) -> None:
        if not self._candidates:
            return
        if self._selected is None:
            self._selected = 0 if step > 0 else len(self._candidates) - 1
        else:
            self._selected = (self._selected + step) % len(self._candidates)
        self._render_rows()

    def _render_rows(self) -> None:
        lines = [
            Text.assemble(" ", self._row_text(i, candidate), " ", style="reverse" if i == self._selected else "dim")
            for i, candidate in enumerate(self._candidates)
        ]
        self.query_one("#search-suggestions", Static).update(Text("\n").join(lines))
