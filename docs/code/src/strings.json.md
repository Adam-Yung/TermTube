# src/strings.json

All UI wording, grouped by area (one top-level object per source module). Edit text here, not in the code. Look keys up with
`src.strings.text`; see `docs/code/src/strings.py.md` for placeholder rules and the keys that are built dynamically.
Wording rules: neutral and professional, sentence case, notices end with a period, "Delete" for files leaving the disk and "Remove" for
entries leaving a list.



`app.incognito_*` and `app_header.incognito` are the notices and header title of incognito.

`download_modal.incognito` warns that a download is saved regardless.

`settings_fields.field_terminal` and `terminal_*` belong to the Settings terminal row; `terminals.unusable` is printed by `src/terminals.py`, outside the UI.
`terminals.none_found` is printed the same way when no terminal is installed or usable.
The Settings page builds its keys: `settings_fields.section_*` and `about_*` per section id, `field_*` and `note_*` per setting key with dots
turned into `_`. A setting without a `note_*` stops the import unless its row says `note=False`. A picker label is `value — explanation`:
the row shows only what stands before the dash. `settings_screen.hint_*` must fit 78 cells, the footer line of an 80 column terminal.
`settings_fields.field_local_show_hidden` and `note_local_show_hidden` label the Local hidden-files row.
`local_search_modal.*` is the Local `/` prompt (title, hint, status line); `help_screen.local_search` is its help row.
`main.no_terminal` is printed on stderr when `termtube` starts the app without a terminal.

`page_indicator.position` is the footer of the list without pages. `help_screen.pageless_*` is its help section.



`cards.frame_*` title the framed boxes of the Modern look, `cards.group_*` head the rows of keys, `cards.comment*` belong to comments.



`doctor.*` is the `--doctor` report, printed outside the UI.

Reviewed: 159100cf new main and local_files messages follow the key-per-module rule it states
