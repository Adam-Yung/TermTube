# src/tui/widgets/video_rows.py

The widgets the list mounts. Clicks are turned into private messages the panel handles, so a click on an unhighlighted row only moves the cursor. The panel sets each row's height. The text is worked out when it is drawn (`_RowText.visual`) from the size the row has then, because the width is not known when the row is made and changes with the window. `markup` reads the theme, falling back to crimson without an app config, and delegates to `row_markup`.

Reviewed: fe81cf0e
