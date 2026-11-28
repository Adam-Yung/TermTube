"""The pages of the main screen. Their order is the tab bar, F1…, the backtick picker's numbers and H/L."""

from __future__ import annotations

from src.strings import text

SEARCH_PAGE = "search"
HELP_PAGE = "help"
PAGES = ("home", "subscriptions", SEARCH_PAGE, "history", "library", "local", HELP_PAGE)


def tab_label(page: str) -> str:
    return text(f"main_screen.tab_{page}")


def picker_label(page: str) -> str:
    return text(f"nav_modal.page_{page}")


def numbered() -> list[tuple[int, str]]:
    """``(1, "home"), …``: the number is both the F key and the picker key."""
    return list(enumerate(PAGES, start=1))


def cycle_order(*, has_results: bool) -> list[str]:
    """The pages H and L step through: Help is a screen of its own, Search only once it has results."""
    return [p for p in PAGES if p != HELP_PAGE and (p != SEARCH_PAGE or has_results)]
