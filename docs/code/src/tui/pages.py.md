# src/tui/pages.py

The one list of the main screen's pages. The tab bar, the `F` keys, the backtick picker, `H`/`L` cycling, the breadcrumb and the help line
`F1–Fn` are built from `PAGES`, so their order and numbers cannot drift.

To add a page: add its id to `PAGES`, add `main_screen.tab_<id>` and `nav_modal.page_<id>` to `src/strings.json`, give it a loader
(`list_sources.py` or `feed_loader.py`), and update `docs/features/keybindings.md` and the help text. Removal, `Enter` and `Backspace`
behaviour stay in `main_screen.py`. The picker has one key per page, so nine pages is the limit (`test_pages.py`).
