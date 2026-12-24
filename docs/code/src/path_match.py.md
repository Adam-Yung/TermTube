# src/path_match.py

Fuzzy matching of file paths for the Local search (`/` on the Local tab). Own code on `re`, no dependency; `src/fuzzy.py` is the
separate list-filter ranking and is reused only for `fold`.

- **Match.** A token matches when its letters occur in order (`a.*?b.*?c`). Several space-separated tokens must all match. The regex does
  the filtering in C; Python scores only the matches. The file name (after the last `/`) is searched first, then the whole path.
- **Score.** 100 minus 4 per letter of gap, plus bonuses for a match inside the file name, at its start, or after a boundary
  (`/ _ - . ( ) [ ]`); minus 2 per folder level and a little for length. The lazy regex takes the first compact match from the leftmost
  start, not the tightest possible one: `xa___ab` matched by `ab` scores the long span. Good enough for names, cheaper than a DP.
- **Positions** (letters to bold) are rebuilt from each token's match start by a greedy `find`, for the best rows only. When folding
  changes the string length (ligatures), positions are empty rather than wrong.
- **`PathIndex`** folds a path once, on `extend`. `extend` may run on the UI thread while `rank` runs on a worker: the folded list
  grows before the path list. `rank(upto=n)` ranks only the first `n` rows, so a caller that read the row count earlier knows exactly what
  `matched` covers. `within` (the `matched` of an earlier, shorter query) narrows a search; the caller must drop it when rows were added
  since (`LocalSearchModal._narrow` keeps the row count for that).
- `rank` keeps two lists of numbers, not a tuple per match: with the app loaded, thousands of new tuples set off full garbage collections that
  took twice as long as the matching. Match starts are worked out again for the best rows only.
- 20 000 paths rank in about 25 ms; the test allows 100 ms (`test_twenty_thousand_paths_rank_quickly`, marked `timing`).

Reviewed: 0da2d801
