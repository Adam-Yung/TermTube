# The screen: lists, detail panel, actions, themes

> Verified: 2027-01-02 03:54 · Sources: `src/tui/screens/main_screen.py`, `src/tui/screens/mixins/list_nav.py`, `src/tui/screens/mixins/detail_focus.py`, `src/tui/screens/mixins/item_actions.py`, `src/tui/widgets/video_list.py`, `src/tui/widgets/action_bar.py`, `src/tui/theme.tcss`, `src/tui/layout.py`
> State: built
> Serves: `ui`
> Owns: `src/tui/fmt.py`, `src/tui/layout.py`, `src/tui/pagination.py`, `src/tui/sliding.py`, `src/tui/views.py`, `src/tui/pages.py`, `src/tui/looks.py`, `src/tui/wheel.py`, `src/tui/card_*.py`, `src/tui/theme.tcss`, `src/tui/screens/__init__.py`, `src/tui/screens/main_screen.py`, `src/tui/screens/nav_modal.py`, `src/tui/screens/mixins/__init__.py`, `src/tui/screens/mixins/app_pages.py`, `src/tui/screens/mixins/comments.py`, `src/tui/screens/mixins/debug_log.py`, `src/tui/screens/mixins/detail_focus.py`, `src/tui/screens/mixins/item_actions.py`, `src/tui/screens/mixins/list_nav.py`, `src/tui/screens/mixins/look_switch.py`, `src/tui/widgets/__init__.py`, `src/tui/widgets/action_bar.py`, `src/tui/widgets/app_header.py`, `src/tui/widgets/detail_panel.py`, `src/tui/widgets/page_indicator.py`, `src/tui/widgets/pageless_list.py`, `src/tui/widgets/sliding_list.py`, `src/tui/widgets/position_rail.py`, `src/tui/widgets/video_*.py`, `src/tui/widgets/row_markup.py`, `src/tui/widgets/list_*.py`, `src/tui/widgets/card_*.py`, `src/tui/widgets/info_box.py`

## What it does

A header and tab bar, then the videos: by default a grid of thumbnail cards with the details below (Modern, described further down); in Classic a paged list beside a detail panel (thumbnail, text, then the Actions grid or the audio bar). Library, History and
Subscriptions add a left side list. `Enter` opens an action menu, the backtick key a page picker, `Ctrl+D` the debug log, `,` the Settings page ([configuration.md](configuration.md)). Four themes; a change shows at once on every open page.

In the Classic look a list page is as many videos as fit the window, so a page never scrolls: `h`/`l` show the next ones. Each video takes about 4 rows, a little more
or less (3 at least) so that a full page ends at the bottom edge. Resizing the window, the filter bar and the debug log change how many fit; the
selected video stays selected. Titles and metadata are cut with `…`, never wrapped.

With **Pageless design** on (Settings, Appearance; Classic only) the list is one piece. `j`/`k` move it past the selected video, which stays at the
same height on screen and slides to the edges at the start and the end. Unselected videos take two lines, so about 16 fit where a page holds 9.
The footer reads `37 of 120`, a slim rail shows the place, and more videos go on below while you move. History names each day at the right
of its first video. Keys: [keybindings.md](keybindings.md).

The `look` setting changes how the lists look. **Classic** is the above. **Modern**, the default, shows the videos as a grid of thumbnail cards: with **Card size** Comfortable,
the default, three videos stand in a row, and with Compact four; a window too narrow for that shows fewer. Every picture is the whole 16:9 thumbnail, and the window's end cuts off the row after the last whole one, which shows that the list goes on; the selected video is always whole. Under them are the title in full, channel, views, age,
length, where you stopped, the playlists it is in and the description, with the keys or the audio player beside them.

From 130 columns the same stands to the right of the cards instead, in four frames: **Video** (title, channel, facts), **About** (the
description without lines that are only ornament), **Comments** (the top ones, read when the cursor rests on a video) and **Actions**
(keys by purpose in aligned columns, or the audio player). The window's height decides the number of rows.
A frame whose words do not fit scrolls: under the mouse, or after `Tab` with `j`/`k` ([keybindings.md](keybindings.md)). Every comment
read is shown whole, and the next 20 are read as you near the end.

`h` `j` `k` `l` move by card: `h`/`l` read on
across the rows, and the grid moves a row at a time so that the selected video stays off the top and bottom rows (with two rows, it stays on
top). At the start and end of the list it goes to the edges. `w`/`W` move a screenful. The footer reads `37 of 120`, and more videos go on
below. The mouse wheel and a trackpad move the grid a row for every few events (`scroll_speed`, Settings, Look). The keys that differ are in [keybindings.md](keybindings.md). The queue page is a list in both looks, because its order is what it is for.

While incognito (`Ctrl+N`) the header reads "Incognito" and the header and footer are tinted.

## How it works

`MainScreen` composes the widgets and takes its behaviour from mixins ([architecture.md](architecture.md)). `VideoListPanel` holds pages,
filter, marks and footer and never fetches; `pagination.py` works out the pages for the height there is. Moving the cursor paints basic fields at once, then loads details and the thumbnail in workers (for a local file, ffprobe and ffmpeg instead of YouTube).
`ActionBar` shows what the screen's `panel_hints()` says applies. `layout.py` and `theme.tcss` set the widths and the narrow layout.
`looks.py` says which list and detail panel the `look` and `pageless` settings mean; `LookSwitchMixin` swaps them in place, with the same rows and
selected video, when Settings closes. `PagelessList` is Classic's list drawn as a moving window (`sliding.py`).
Modern is `CardListPanel` and `CardInfo`, with the arithmetic in `card_fit.py` (from the terminal's cell size) and comments read by `CommentsMixin`; its pictures are described in [thumbnails.md](thumbnails.md).

## Code

`src/tui/screens/main_screen.py`, `src/tui/screens/mixins/list_nav.py`, `src/tui/screens/mixins/detail_focus.py`, `src/tui/screens/mixins/item_actions.py`,
`src/tui/pagination.py`, `src/tui/widgets/list_pages.py`, `src/tui/widgets/video_list.py`, `src/tui/widgets/row_markup.py`, `src/tui/widgets/action_bar.py`, `src/tui/widgets/detail_panel.py`, `src/tui/theme.tcss`. Mirrors under `docs/code/`;
decisions in `docs/decisions/ui.md`.

## Rules that must hold

| Rule | Test |
|---|---|
| A cursor move skips hidden player keys. A paused title reflows on resize. | `test_moving_the_cursor_leaves_hidden_player_keys_alone`, `test_modern_progress_paints_one_title_and_reflows_paused_playback` |
| URL helpers receive the chosen row off the UI thread. | `test_url_helpers_use_the_original_row_off_thread` |
| Modern skips the detail thumbnail and the metadata timer on complete rows. | `test_modern_focus_skips_the_detail_thumbnail_and_known_metadata` |
| Changing focus invalidates replies already queued for display. | `test_a_focus_reply_handed_to_the_ui_after_a_move_is_ignored` |
| The UI thread never blocks on the network or on large file work. | none yet |
| Focus fills incomplete video details and ends loading even without About text. | `test_focus_completes_a_snippet`, `test_empty_reply_finishes_loading_about`, `test_modern_about_finishes_when_a_video_has_no_description` |
| Text from outside (titles, errors) is escaped before it is parsed as markup. | `test_list_row_shows_the_title_text`, `test_list_row_shows_the_age_text_youtube_sent`, `test_notice_text_with_brackets_is_shown_literally`, `test_an_unexpected_error_text_with_brackets_is_shown_as_text`, `test_brackets_from_outside_are_shown_literally`, `test_every_comment_is_shown_whole_with_its_text_as_it_is`, `test_a_wide_window_frames_the_details_beside_the_cards` |
| A list page fits its list exactly: no scrolling, no row cut off, no wrapped text. | `test_every_page_is_exactly_what_is_on_screen`, `test_history_pages_with_day_headers_fit` |
| A change of height keeps the selected video, the marks and every loaded row, and fetches nothing. | `test_resizing_keeps_the_selected_video_the_marks_and_every_row`, `test_a_resize_near_the_end_of_home_does_not_fetch` |
| The list without pages fills its height with whole rows, and a screenful skips no video. | `test_the_rows_add_up_to_the_height`, `test_a_screenful_down_and_up_skips_no_video_and_ends_at_both_edges` |
| Rows that arrive or are dropped do not move the list without pages. | `test_more_rows_go_on_below_without_moving_the_view`, `test_the_memory_bound_drops_the_start_without_moving_the_view` |
| A theme change restyles the pages underneath Settings too. | `test_a_theme_change_restyles_this_page_and_the_one_underneath` |
| In Modern the pictures are 16:9, the cards go across the whole width, and at least one row is whole. | `test_every_picture_is_16_by_9_to_within_half_a_row_and_a_row_of_cards_is_whole`, `test_all_four_edges_of_the_16_by_9_picture_show_and_no_bars`, `test_every_page_has_whole_cards_across_its_box` |
| In Modern a cut-off card is not counted as seen, and choosing it brings it in whole. | `test_the_cut_off_row_is_not_counted_and_a_click_brings_it_in`, `test_a_sixel_the_window_cuts_off_holds_only_the_rows_that_show` |
| In Modern the cursor reads on across the rows and stays off the outer ones; the grid moves by rows. | `test_left_and_right_read_on_across_the_rows`, `test_the_selected_card_stays_off_the_outer_rows`, `test_a_whole_screen_turns_without_skipping_a_video` |
| A History day is named where it starts and on the first card on screen; pictures near the screen are asked for in order, all at one size. | `test_a_day_is_named_where_it_starts_and_on_the_first_card_of_the_grid`, `test_pictures_are_wanted_on_screen_then_below_then_above_all_at_one_size` |
| A move inside the grid redraws no picture, and every picture has one size. | `test_only_a_move_of_the_grid_redraws_pictures`, `test_pictures_are_wanted_on_screen_then_below_then_above_all_at_one_size` |
| In Modern, rows that arrive do not move the cursor, and its end asks for more once. | `test_rows_that_arrive_below_leave_the_cursor_where_it_is`, `test_the_end_of_the_list_asks_for_more_once` |
| Changing looks or the window's size keeps the selected video, the marks and the rows. | `test_there_and_back_through_settings_keeps_what_was_chosen`, `test_a_resize_keeps_the_video_and_every_row` |
| In Modern, details that arrive late, comments and the audio player move nothing. | `test_details_that_arrive_late_move_no_line`, `test_the_player_has_a_place_and_moves_nothing`, `test_late_comments_move_nothing_and_narrowing_puts_the_details_below` |
| The keys of the framed column stand in columns. | `test_the_keys_of_the_framed_column_stand_in_columns` |
| A flick of the wheel or a trackpad moves row by row, at the speed of the setting. | `test_a_trackpad_flick_moves_the_grid_row_by_row`, `test_a_flick_moves_one_row_for_every_few_events` |
| What does not fit a box about the video scrolls, from the keyboard too, and a box that goes away gives the keys back. | `test_tab_reads_the_boxes_with_more_to_show_and_escape_returns`, `test_tab_goes_on_from_the_boxes_to_the_side_list`, `test_a_box_that_goes_away_gives_the_keys_back` |
| The next page of comments is read once, only when the reader nears the end, and never again after a rate limit. | `test_the_next_comments_are_read_once_and_only_near_the_end`, `test_a_refused_next_page_is_said_and_ends_the_asking`, `test_the_next_page_is_the_lists_own_token_not_a_replys` |
| Comments are asked for only where the cursor rests, and never again after a rate limit. | `test_comments_are_asked_only_where_the_cursor_rests_and_never_after_a_rate_limit` |
| A key that cannot act says why. | `test_transport_keys_say_nothing_is_playing`, `test_youtube_actions_answer_with_a_reason_and_are_hidden_from_the_menu` |
| Keys are defined in `src/tui/keymap.py` only ([keybindings.md](keybindings.md)). | none yet |

## Limits

- At 80x24 the Actions panel fits about 8 entries; entries that do not fit end in a `…` cell.
- A list under 3 rows high shows one video and no day headers.
- Modern with real images was seen in kitty 0.51 (2026-12-26), not in a sixel terminal. At 80x24 its information area has 4 rows.
- A move of the grid redraws every picture on it. With sixel each is sent again, which may flicker (not seen).
- In tmux the cards are half-block art (thumbnails.md): shapes and colours show, detail does not.
- The look in Windows Terminal is not checked.

## How to check it

`src/tests/unit/test_pagination.py`, `src/tests/unit/test_row_markup.py`, `src/tests/tui/test_page_fit.py`, `src/tests/unit/test_sliding.py`, `src/tests/tui/test_pageless_list.py`, `src/tests/tui/test_pageless_views.py`, `src/tests/tui/test_layout_audit.py`, `src/tests/tui/test_screen_layout_audit.py`, `src/tests/tui/test_row_actions.py`, `src/tests/tui/test_markup_escaping.py`, `src/tests/unit/test_theme_wiring.py`, `src/tests/tui/test_modern_look.py`, `src/tests/tui/test_modern_navigation.py`, `src/tests/tui/test_modern_inspector.py`, `src/tests/unit/test_comments_parser.py`, `src/tests/unit/test_card_fit.py`, `src/tests/unit/test_card_text.py`.
