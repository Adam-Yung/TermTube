from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Static

from src.strings import text
from src.tui import pages


class NavModal(ModalScreen[str | None]):
    """Page picker opened by the backtick key. Returns the page id, or None if cancelled."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=False),
        Binding("q", "cancel", "Cancel", show=False),
        *[Binding(str(number), f"pick('{page}')", show=False) for number, page in pages.numbered()],
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="nav-dialog", classes="dialog"):
            yield Static(text("nav_modal.title"), id="nav-title", markup=True)
            for number, page in pages.numbered():
                yield Static(
                    f"[#ff4444]{number}[/#ff4444]  {pages.picker_label(page)}",
                    classes="nav-row",
                    markup=True,
                )
            yield Static(text("nav_modal.hint"), id="nav-hint", markup=True)

    def action_cancel(self) -> None:
        self.dismiss(None)

    def action_pick(self, page: str) -> None:
        self.dismiss(page)
