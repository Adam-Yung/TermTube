# src/tui/screens/settings_screen.py

The Settings page: `#settings-menu` (one `SectionItem` per section) and `#settings-list` (a `SectionHeading` and the `SettingRow`s of every section). What the user sees is in `docs/features/configuration.md`; the rows come from `FIELDS` (`docs/code/src/tui/settings_fields.py.md`), what clear, reload and the theme do is in `SettingsActionsMixin`. Why it looks like this: `docs/decisions/config.md` (2026-12-26).

- **Every row is always mounted.** `_show_items` hides and disables what is not wanted. Disabled matters as much as hidden: `ListView` skips disabled items, not hidden ones, so a hidden row left enabled would take the cursor.
- **`ListView.Highlighted` arrives late.** Two quick moves in the menu deliver the first message after the second move, so the handler reads the menu's current index, not the item in the message. During a search the menu has no index.
- **Focus decides what the keys mean.** `_row()` is None while the menu has the focus, so `Backspace` there resets nothing.
- **A text field keeps every key** but `Esc` (edit) or `Esc`, `Tab`, `Down` (search): `check_action` refuses the page's bindings. An `Input` consumes printable keys itself; the refusals cover the ones it passes on. `Down` also passes through the list the field sits in, see `SettingsList` in `settings_rows.py`.
- **An open edit or an armed clear ends when focus or the cursor goes elsewhere** (`_settle_row`). This hangs on the focus arriving somewhere, not on the field losing it: Textual takes the focus away when the terminal window loses it and gives it back later, and switching windows to copy a path must not cancel the edit.
- `Esc` leaves one thing at a time: the edit, the search, the page.
- A picker's answer goes to the row that opened it (`partial`), not to the highlighted one. The terminal picker's "Custom path…" opens the text field instead of saving; it starts empty unless the setting already holds a path.
- `VERTICAL_BREAKPOINTS` puts `-short` on the page under 32 lines, which drops the empty line between rows.

Known limits: at 80x24 a section with several long values scrolls; the page always opens on the first section.

Theme and scroll speed act as soon as they are changed; the looks wait for the page to close.
