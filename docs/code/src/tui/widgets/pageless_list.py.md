# src/tui/widgets/pageless_list.py

`PagelessList` is Classic without pages: `SlidingList` (position, asking for more, keeping place: see its mirror) with line rows. Window
arithmetic: `src/tui/sliding.py`. Decision: `docs/decisions/ui.md` (2026-12-26).

## Invariants

- **Row widgets stay.** `_pool` holds the row widgets, `_rows` those in use; a move hands them other entries (`VideoListItem.show`) instead of
  mounting new ones, which is what keeps a held `j` cheap. `#list-view` can therefore hold rows with `display` off. It never scrolls.
- `h`/`l` go through `turn_page` like the paged list.
- A day label takes no line of its own: it ends the title line of the first video of each day, and of the top row.
- `_Rows` turns the keys Textual's list view keeps for itself (arrows, PgUp, PgDn, Home, End) into the screen's actions. Handlers named `on_*` run
  for every class in the inheritance chain, so this class overrides plain methods (`_point_at`) and not the base's handlers.

The wheel moves the cursor one row for every few events (`SlidingList.wheel`).
