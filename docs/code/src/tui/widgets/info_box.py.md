# src/tui/widgets/info_box.py

One frame about the selected video: a `VerticalScroll` around the words. `CardInfo` fills it for its width, which leaves out the
scrollbar's gutter (kept always, so the bar appearing rewraps nothing).

`CardInfo` lets it take the focus only while there is more to see (`can_focus`), so neither `Tab` nor a click parks the keys in a box that
cannot move. `OWNS_NAV_KEYS` keeps the screen from pulling the focus back to the cards at the first `j`. `keymap.INFO_BOX` holds its
keys; the row keys are not there and reach the screen. The round that `Tab` walks is in `ListNavMixin._next_box`, the side list at
its end in `LibraryRailMixin`. Tests: `src/tests/tui/test_modern_inspector.py`.

`NearEnd` is posted while scrolling down within a box's height of the end; only Comments has a next page to read.
