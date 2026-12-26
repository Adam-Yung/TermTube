# src/tui/pagination.py

The arithmetic behind "a page is what fits": how many entries a height holds, how tall each is, and the cut of a list into pages. It imports nothing from Textual, so the rules are tested on every height without a terminal (`src/tests/unit/test_pagination.py`). `ListPagesMixin` is the caller. Decision: `docs/decisions/feeds-and-paging.md` (2026-12-26).

- An entry is 4 rows ideally (two text lines, a blank one above and below) and never under 3. The count whose average height is closest to 4 wins; on a tie, the fewer and taller entries. Below two entries' worth of height one entry takes it all.
- The heights of a full page add up to the height exactly and differ by one row at most, the taller ones spread out, the first row among them.
- A short last page keeps the heights of a full page, so rows do not change size between pages.
- **Headers.** They depend on how many entries fit and take room away from them, so a grouped page is cut one at a time. The label of a day that goes on is repeated on top of the next page. Under 3 rows of height there are no headers: the two text lines matter more.
