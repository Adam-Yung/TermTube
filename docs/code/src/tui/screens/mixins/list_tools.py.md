# src/tui/screens/mixins/list_tools.py

Mark, remove and undo for `MainScreen` (`ChannelScreen` has only the filter). Marks live in `VideoListPanel`; this mixin owns the removal question and the undo slot.

## Extension point: `_removals()`

The mixin has no default for it: the screen provides it (`MainScreen`).

A dict from tab id to `Removal(remove, restore, reload, noun)`. `remove(entries)` deletes and returns copies of the removed records; `restore(records)` puts them back; `reload()` returns the tab's entries as they are now (the panel re-pages from it, so day headers, the filter and the page stay right). `history`, `library` and the Playlists views (`playlists`, `playlist:<id>`, from [playlist_tools.py](playlist_tools.py.md)) have one. A tab without an entry answers `D` with a hint from `_NOT_REMOVABLE` (or a generic line); `label` names where an undo puts things back (default: the tab name).

## Flow

- `D` targets the marked rows, else the highlighted row, and shows the question in the action bar (`ActionBar.show_prompt`). `_pending_remove` holds the targets; `_cancel_removal_prompt` (called by `_start_view`) drops the question when the list is replaced, so a late `y` never removes from the wrong list.
- `on_key` runs while a question is open: `y` confirms, any other key cancels, and the event is stopped and default-prevented so it reaches no binding (a stray `j` or `q` must not act). The mixin precedes `ListNavMixin` in the MRO so its `on_key` runs first.
- After removal the cursor goes to the next surviving row (else the previous one) on whichever page it now lives.
- `_undo` keeps one removal for 30 s (`time.monotonic`). `u` restores it even after a tab change; the list is re-paged only when that tab is showing. Records are copies: `history.all_entries()` shares its dicts with the store.

`Removal` also has `ask(targets) -> (question markup, {key: choice})` for tabs with more than yes/no, `permanent` (files deleted: no undo entry, the notice says the files are gone), and `remove(targets, choice)` takes the chosen value (`""` for the plain y/N). The Library handler is in [tui/library_delete.py](library_delete.py.md).

Hooks a screen can override: `_removal_key()` (which `_removals()` entry `D` and `u` use; the Library screen switches to `playlists` while its rail has focus), `_delete_targets()` (the rows `D` acts on) and `_after_removal()` (no default here; `LibraryRailMixin` provides it; called after a removal and after an undo).

- `_delete_targets` drops folder rows (Local tab): marking a page with `M` never makes a folder a target or a "could not be deleted".

Reviewed: 9a2c6969 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
