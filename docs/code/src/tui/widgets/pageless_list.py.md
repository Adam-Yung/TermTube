# src/tui/widgets/pageless_list.py

`PagelessList` is Classic without pages: `VideoListPanel` with another way to draw and to move. What the panel holds, the filter, marks, notes and
loading are the base's. Window arithmetic: `src/tui/sliding.py`. Decision: `docs/decisions/ui.md` (2026-12-26).

## Invariants

- **Position.** `_first` is the first entry on screen, `_place` the row of the selected one. Every move ends in `_put`, which draws the window.
- **Row widgets stay.** `_pool` holds the row widgets, `_rows` those in use; a move hands them other entries (`VideoListItem.show`) instead of
  mounting new ones, which is what keeps a held `j` cheap. `#list-view` can therefore hold rows with `display` off. It never scrolls.
- **A page of the base is one screenful from the start.** It exists for the memory bound and for asking for more once a screenful; nobody sees it.
- **More is asked for by a message.** `MoreWanted` goes out on a new screenful or on the last entry, never on every step: a held `j` at the end of
  a list whose source fails would otherwise ask without a pause. `h`/`l` go through `turn_page` like the paged list.
- **Waiting does not replace the list.** `show_next_page_loading` and `stop_waiting` do nothing; the footer note says that more is coming.
- **Nothing jumps.** After rows were added, dropped or the height changed, `_keep_place` keeps the selected video on its row, or at the steady place
  when it was there.
- `PageShown` waits 0.15 s for the list to rest, because the Local tab reads file lengths on it.
- A day label takes no line of its own: it ends the title line of the first video of each day, and of the top row.
- `_Rows` turns the keys Textual's list view keeps for itself (arrows, PgUp, PgDn, Home, End) into the screen's actions. Handlers named `on_*` run
  for every class in the inheritance chain, so this class overrides plain methods (`_point_at`) and not the base's handlers.
