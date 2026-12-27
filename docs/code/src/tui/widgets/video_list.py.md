# src/tui/widgets/video_list.py

`VideoListPanel` puts one page on screen. What it holds and how that is cut into pages is `list_pages.py`; its other parts are mixins too: cursor and click messages (`list_cursor.py`), filter (`list_filter.py`), marks and footer (`list_footer.py`). Row widgets are `video_rows.py`, their text `row_markup.py`. `HeaderListItem`, `VideoListItem` and `FilterBar` are importable from this module. Everything that fetches (`FeedLoaderMixin`, `ChannelScreen`) pushes entries in; this widget never fetches.

## Invariants

- **A page is what is on screen.** Rows get their exact height from the `Page` and `#list-view` never scrolls.
- **A change of height keeps the place.** `on_resize`, the filter bar and new entries all end in `_keep_place`: the page that now holds the selected video is shown. When the page still starts alike, `_fit_rows` resizes the rows and adds or removes some at the end; otherwise the rows are replaced with `ListView.Highlighted` held back, so nobody reloads the details of a video that was selected already. Neither path counts as paging, so neither fetches ahead.
- **The wanted row.** Between a redraw and `_place_cursor` the list has no highlight; `_wanted` holds the entry meanwhile, or a second resize in a row would land on the first one.
- **No blank frame.** `_place_cursor` waits for the old rows to go and the new ones to come inside `App.batch_update`.
- **Paging contract.** `load_page` returns False when the page is not held. `can_go_next`/`can_go_prev` are False while loading. `show_next_page_loading` moves `_current_page` past the last page and shows the spinner; `append_pages(show=True)` then lands on the first new entry, which can be in the middle of a page that was short before.
- **Redraw while quitting.** Textual counts every widget as detached once the app is exiting and raises on a mount, so `_mount_rows` skips it; a redraw still waiting at quit is dropped.
- **Page message.** `PageShown` is posted whenever other rows are put on screen, a resize included; the Local tab reads the lengths of `shown_entries` on it. It carries no rows, because they can change before it is handled.
- **Selection message.** `ListView.Highlighted` becomes `VideoListPanel.Selected` (cursor moved); Enter and double-click become `Activated`. A single click on the highlighted row activates; on another row it only moves the highlight.
- `update_entry_by_id` swaps an enriched entry into the held list and repaints its row, so metadata that arrives after the row was drawn shows up without reloading the page. `settings_actions.py` also repaints rows (`refresh_markup`) after a theme change.

## Filter, marks, headers

- **Two page sets.** `_pages` is always the full loaded set. While a filter is active the list shows `_filtered_pages` (ranked matches from `src/fuzzy.py`); `total_pages`, `can_go_*`, `load_page` and the indicator follow the shown set. The home stash and the memory bound ignore the filtered view.
- **Filter bar** (`FilterBar`, an `Input` docked above the indicator): every keystroke re-ranks; Enter keeps the filter and returns focus to the list; Esc (bar or, via `close_filter`, the screen) drops it and puts the cursor back on the same video. Emptying the field drops the filter but keeps the bar open. Typing letters never reaches bindings because `Input` consumes printable keys. The bar takes one row from the page.
- **Marks** are ids in `_marked`; they survive paging, are pruned by `replace_entries` and cleared by `clear_and_set_loading`. `M` marks the shown page, or unmarks it when all of it is marked.
- **Day headers.** `set_view_options(group_by=...)` puts a disabled `HeaderListItem` above the first row of each day and of each page. Headers exist only in the `ListView`: counts and `_items_by_id` never see them; `cursor_first` skips them and Textual's cursor skips disabled items. They are not drawn while filtering (a ranked list is not chronological).
- `set_hidden(count, showing=)` puts `N hidden` (or `played shown`) in the footer note; cleared by `clear_and_set_loading`.
- `set_notice(text)` is a standing footer note (the Home `↑ N new · r to refresh`), cleared by `clear_and_set_loading`; unlike `set_progress` an extension does not clear it.
- `set_progress(text)` adds in-flight work ("loading 30 more…") to the footer note; `clear_and_set_loading` clears it.
- `replace_entries(entries, focus_id)` swaps the full set after a removal or undo and keeps filter, marks and page.

`set_matcher(fn)` swaps how the filter ranks entries (default `fuzzy.rank`); the feed loader sets it per view.

`set_breadcrumb`, `set_empty_message` and `set_error_message` escape their text (a raw exception such as `[youtube] id: ... [/x]` crashed the markup parser) and `set_error_message` cuts it at 400 characters; they hide the list and show `#list-message`, a wrapping Static, so a long message (or the multi-line "Feed loading failed" notice) is not cut to the breadcrumb's single line. `load_page`, `clear_and_set_loading` and `show_next_page_loading` hide it again.

## What a look may override

`LIST_VIEW` and `INDICATOR` name the widgets composed. `turn_page(step)` is `h`/`l`, `stop_waiting()` ends a wait that brought nothing, and
`MoreWanted` is how a list that moves by the row asks the screen for more. `pageless_list.py` uses all of them.

`_put_rows` replaces the rows on screen and puts the cursor on the wanted one; the Modern look overrides it. `_show_rows` only switches between the list, the message and the loading line.
