# src/tui/screens/local_search_modal.py

The `/` prompt on the Local tab: a `PromptListModal` over the folders and media files under the Local folder and its subfolders.
Returns the absolute path picked; `LocalTabMixin._on_local_pick` opens it. Imported only when `/` is pressed on that tab, so no
other tab pays for `path_match` or the walk.

- **Two worker groups.** `local_walk` runs `local_files.walk` and posts each batch to the UI thread (`_add_rows`, which extends the
  `PathIndex`); `local_match` (`_rank`, exclusive) ranks the index for the typed text. Results carry a sequence number and are dropped
  when a newer keystroke exists, like `SearchModal`'s suggestions. A batch arriving schedules one re-rank 150 ms later, so indexing 20 000
  entries does not run a full rank per batch.
- **Narrowing.** `_narrow` holds the last query, its matches and the row count then. A longer query that extends it ranks only those
  matches, unless rows were added since.
- Enter picks the highlighted row, else the first row. When the ranking of the last keystroke has not arrived (`_shown_query` differs from
  `_query`), `_submitted_value` ranks synchronously first (a few ms), so Enter never picks from an older query. Rows are Rich `Text`, with
  matched letters bold, cut at the front to one line: a file name is never parsed as markup (`Song [id].mp4`, `a\b [/x]` once broke the
  render).
- The hint shows `indexing… N found`, then the count, and a note when a cap stopped the walk (`local_files.walk`).
- No network: `innertube.fetch_suggestions` is never called here (`test_local_search.py` fails if it is).

Reviewed: d7dc6fdf Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
