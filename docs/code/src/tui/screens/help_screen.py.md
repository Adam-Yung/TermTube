# `src/tui/screens/help_screen.py`

The keyboard reference modal (`?`, F7, the Help tab). Content is data: `_SECTIONS` is a list of `(title, [(keys, description)])`,
rendered by `_render_help` with the theme colour. It must match `src/tui/keymap.py` and `docs/features/keybindings.md`; `tests/unit/test_keymap.py` fails when a
keymap key is missing from `_SECTIONS` or from the doc, so a key change touches all three in the same commit.

The text is Rich markup. Literal brackets in key names (`[ / ]`) are safe only because a space follows `[`; do not write `[x]` forms.

The box is `#help-outer` in `theme.tcss` (90% high, 80% wide up to 100); the text scrolls inside `#help-scroll`.
Theme colours come from `action_bar.THEME_COLORS`, except crimson, which is a brighter red here.

The jump line's `F1–Fn` range is computed from `tui/pages.py`.

`Ctrl+N` (incognito) is listed in the app section.
`Ctrl+C` (quit) sits in the same section; `Ctrl+Q` is not bound.

The Local section lists `/` (fuzzy search of the folder tree, `LocalSearchModal`).

The sections "Modern look" (first, as it is the default) and "Pageless design" list the keys that differ there; both are always shown, so the help also answers before
the look is chosen.

Reviewed: 9f23239a three rows added to the Modern section; the page is built as before
