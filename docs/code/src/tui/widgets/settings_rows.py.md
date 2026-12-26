# src/tui/widgets/settings_rows.py

The widgets of the Settings page (`docs/code/src/tui/screens/settings_screen.py.md`). They show and hold; the screen decides and saves.

- `SettingRow` is a two-column grid: name, value, and the note across both. The value and the text field share the second cell; `-editing` swaps them. Rows that take typed text (`Field.parse`) carry their `Input` from the start: mounting it on demand would make opening the field asynchronous.
- Long values wrap instead of being cut, so a path is always readable whole.
- `say` puts an answer in place of the note, `quiet` brings the note back. The colours for good, warning and refusal are fixed: they mean the same in every theme.
- A click anywhere in an item selects it in a `ListView`, the text field included. `SettingRow.on_click` stops that while the field is open, or a click to place the text cursor would take the focus and start over.
- `SettingsList` refuses its own keys unless it has the focus itself. The `Input` sits inside it and passes `Up` and `Down` on, which would move the cursor and drop the edit.
