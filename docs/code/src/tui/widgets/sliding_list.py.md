# src/tui/widgets/sliding_list.py

`SlidingList` is `VideoListPanel` with a window over the entries in place of pages. `PagelessList` draws it as lines, `CardListPanel` as a grid of cards. What the panel holds,
the filter, marks and loading are the base's. Window arithmetic: `src/tui/sliding.py`. Decision: `docs/decisions/ui.md` (2026-12-26).

## Invariants

- **Position.** `_first` is the first entry on screen, `_place` counts from it to the selected one. Every move ends in `_put`, which draws.
- **A page of the base is one screenful from the start.** It exists for the memory bound and for asking for more once a screenful; nobody sees it.
- **More is asked for by a message.** `MoreWanted` goes out on a new screenful or on reaching the end (`_is_end`), never on every step: a held
  `j` at the end of a list whose source fails would otherwise ask without a pause.
- **Waiting does not replace the list.** `show_next_page_loading` and `stop_waiting` do nothing; the footer note says that more is coming.
- **Nothing jumps.** After rows were added, dropped or the size changed, `_keep_place` keeps the selected video where it was (`_kept_place`).
- `PageShown` waits 0.15 s for the list to rest, because the Local tab reads file lengths on it.

`wheel` counts wheel events (`wheel.py`) and calls `roll`, which moves the cursor a row; the card grid overrides `roll`.

Reviewed: 528e23bf Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
