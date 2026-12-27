# src/tui/widgets/list_footer.py

Marks and the footer note of the panel; what each part means is in `video_list.py.md`. A redraw of the footer never changes its height: the indicator is one row.

`_footer_place` (what the indicator counts), `_status_parts` and `note_extended` are separate so that the list without pages can say `37 of 120` and leave out the totals that repeat it.
