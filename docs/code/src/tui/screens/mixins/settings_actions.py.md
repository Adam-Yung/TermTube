# src/tui/screens/mixins/settings_actions.py

The part of `SettingsScreen` that reaches beyond the config: clearing data, re-reading the file, restyling the app.

- A clear is called only after the second `Enter`; the screen holds that step. The cache is cleared in the `settings_clear` worker because it unlinks many files; its answer is dropped when the page has closed meanwhile.
- `Config.reload()` returns an error string and leaves memory untouched on a YAML or read failure; a success re-applies the theme and refreshes every row.
- **Theme:** the `theme-*` class goes on the app, but Textual then restyles only the screens it is drawing. Settings covers the whole terminal, so the pages underneath would keep the old accent until something else restyled them: each screen in the stack is restyled here. Widgets that bake the accent into Rich markup (`VideoListItem`, `ActionBar`) are re-rendered too; pure TCSS cannot reach those (`theme.tcss.md`).
- `cache_ttl` edits need nothing here: `Config` mutates its `cache_ttl` dict in place and the cache holds the same object.

A theme change also redraws `CardGrid` with its pictures, whose labels and selection read the accent while drawing.
