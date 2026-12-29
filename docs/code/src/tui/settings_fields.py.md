# src/tui/settings_fields.py

The table behind the Settings screen: one `Field` per setting (key, label, kind, section, how to read it, how to validate typed text). `SettingsScreen` renders and edits whatever is in `FIELDS`; adding a setting means adding a row here, a typed accessor in `Config`, and a line in `docs/features/configuration.md`.

## Rules

- `key` is a `Config` key; `section.name` (`sponsorblock.enabled`, `cache_ttl.home`) reaches into the two nested sections through `Config.get/set/reset`.
- `kind` drives the page: `bool` toggles, `choice` opens `QualityModal` as a picker, `text` and `int` open the text field in the row, `action` runs a command (clear, reload), `info` is a read-only line the cursor skips. `stored` is every kind that is a config key: only those have a default, a changed mark and a reset.
- Every `parse` raises `Refused` with a one-line reason; the page shows it and keeps the old value. Nothing falls back silently.
- The download name templates use `downloads.check_template`, the same guard `_outtmpl` applies at download time, so Settings and the download path cannot disagree.
- `parse_dir` accepts an existing writable directory, or a path whose nearest existing parent is a writable directory (`downloads.py` creates the rest). It does not create anything itself.
- `SECTIONS` sets the order of the side menu; inside a section rows follow `FIELDS`. A new row goes in the section that answers "where would I look for this": how it looks (`DISPLAY`, shown as Appearance), how it plays, files, what is remembered, how long things are cached, the YouTube session, the app itself. There is no "other" section.
- Every row needs a `note_*` text that says what it does (`note=False` only for a line that explains itself, "In use"). The search on the page looks through section, name, note and key.
- `changed` compares the raw stored value with `default_setting`, so a hand-edited value the app ignores (an unknown theme) also shows as changed.
- `dangerous` goes by the `clear_` prefix: such a row is red and asks before it runs. A new action that deletes something must take that prefix.
- `local_show_hidden` sits with the files; Local reads it at each load, so it applies at the next one.
- Value ranges (`history_max` 50..5000) mirror the clamps in `Config`; a value typed outside them is refused, a value hand-edited into the YAML is clamped on read.
- Cache TTLs accept 60 s to 30 days. `cache_ttl.subscriptions` has no row: nothing reads it yet (see `docs/features/configuration.md`).
- `browser_status` is the Account section's "In use" line; it asks `Config.resolved_browser`, the same resolver mpv's cookie flags use.

`browser_options` and `terminal_options` look at the machine when the picker opens, not when the page does.

`parse_int` returns the shared bounded parser bound to its limits.

`terminal` is a `choice` with a `parse` too: its picker is built from the installed terminals (`terminal_options`), and its last row, `CUSTOM_TERMINAL`, opens the text field, which `parse_terminal` checks with the rule the launcher itself uses (`terminals.usable`).

`pageless` stands under Appearance; its note says that it is for Classic only and applies when Settings closes.

`look` applies when Settings closes, through `LookSwitchMixin`; the row only stores it. So does `card_size`: the same resume reflows the list.

`scroll_speed` applies at once, through the Settings screen (`TermTubeApp.apply_scroll_speed`).
