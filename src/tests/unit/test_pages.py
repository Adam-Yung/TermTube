"""One list defines the pages: every key, label and cycle order follows it."""

from src.tui import pages
from src.tui.screens.main_screen import MainScreen
from src.tui.screens.mixins.local_tab import LOCAL_TAB
from src.tui.screens.nav_modal import NavModal


def test_every_page_has_its_f_key_picker_number_and_labels():
    f_keys = {b.key: b.action for b in MainScreen.BINDINGS if b.key[:1] == "f" and b.key[1:].isdigit()}
    picker = {b.key: b.action for b in NavModal.BINDINGS if b.key.isdigit()}
    assert f_keys == {f"f{n}": f"goto_tab('{page}')" for n, page in pages.numbered()}
    assert picker == {str(n): f"pick('{page}')" for n, page in pages.numbered()}
    assert all(pages.tab_label(p) and pages.picker_label(p) for p in pages.PAGES)
    assert LOCAL_TAB in pages.PAGES and len(pages.PAGES) <= 9


def test_cycling_skips_help_and_search_without_results():
    assert pages.cycle_order(has_results=False) == ["home", "subscriptions", "history", "library", "local"]
    assert pages.cycle_order(has_results=True) == ["home", "subscriptions", "search", "history", "library", "local"]
