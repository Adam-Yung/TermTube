# src/tui/screens/mixins/local_tab.py

The Local tab (`F6`) on `MainScreen`: one folder of the disk in the shared list. Decision: [../../../../../decisions/local-files.md](../../../../../decisions/local-files.md).

- **Loading.** `ListSourcesMixin._source_loader` maps `local` to `_load_local`, which runs on the `feed_loader` thread, so a new tab
  or folder cancels it through `_feed_session` (the listing also polls it per entry). `_show_local` runs on the UI thread and puts the
  cursor on `_local_focus`, on whatever page holds it (`page_of`): going up lands on the folder just left.
- **Lengths.** `VideoListPanel.PageShown` (posted whenever other rows are put on screen) starts `_local_lengths_worker` for the files that lack a
  length. `exclusive` ends the previous page's run at its next file, and `_feed_session` ends it when the view changed. Only `duration` is set, on the
  row as it is held at that moment: `_kick_focus` skips a row that has a `description`, and the cursor's own details may have arrived meanwhile.
- **Navigation.** `MainScreen._activate_entry` sends folder rows to `_open_folder`; `action_nav_back` (Backspace, Esc) calls `_local_up`, which goes up from `_local_dir`, not from the rows on screen (those still show the previous folder while the next loads, so a second quick Backspace would be lost).
  The folder lives in `_local_dir` for the session; `r` re-reads it.
- **Removal.** `_local_removal` is the tab's `Removal`: permanent; folder rows never reach it (`ListToolsMixin._delete_targets`); `reload` returns the rows in memory minus the deleted ones, so `D` never rescans a slow disk on the UI thread.
- `_load_local` passes `config.local_show_hidden` to `list_folder`; `PlaylistRowsMixin` passes it to `folder_tracks`, so a folder plays what its listing shows.
- `/` on this tab goes to `_open_local_search` (`SearchTabMixin.action_search` routes it). A picked folder opens through `_open_folder`; a
  picked file sets `_local_dir` to its folder and `_local_focus` to `file_row_id`, so `_show_local` puts the cursor on it.
- Row actions that need YouTube are hidden or answer with a reason in `ItemActionsMixin`; folder rows play their files through
  `PlaylistRowsMixin._playlist_source`.

Reviewed: 4988eef2
