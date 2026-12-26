# The screen: lists, detail panel, actions, themes

> Verified: 2026-12-26 23:59 · Sources: `src/tui/screens/main_screen.py`, `src/tui/screens/mixins/list_nav.py`, `src/tui/screens/mixins/detail_focus.py`, `src/tui/screens/mixins/item_actions.py`, `src/tui/widgets/video_list.py`, `src/tui/widgets/action_bar.py`, `src/tui/theme.tcss`, `src/tui/layout.py`
> State: built
> Serves: `ui`
> Owns: `src/tui/fmt.py`, `src/tui/layout.py`, `src/tui/pagination.py`, `src/tui/views.py`, `src/tui/pages.py`, `src/tui/looks.py`, `src/tui/theme.tcss`, `src/tui/screens/__init__.py`, `src/tui/screens/main_screen.py`, `src/tui/screens/nav_modal.py`, `src/tui/screens/mixins/__init__.py`, `src/tui/screens/mixins/app_pages.py`, `src/tui/screens/mixins/debug_log.py`, `src/tui/screens/mixins/detail_focus.py`, `src/tui/screens/mixins/item_actions.py`, `src/tui/screens/mixins/list_nav.py`, `src/tui/screens/mixins/look_switch.py`, `src/tui/widgets/__init__.py`, `src/tui/widgets/action_bar.py`, `src/tui/widgets/app_header.py`, `src/tui/widgets/detail_panel.py`, `src/tui/widgets/page_indicator.py`, `src/tui/widgets/video_*.py`, `src/tui/widgets/row_markup.py`, `src/tui/widgets/list_*.py`

## What it does

A header and tab bar, a paged list, and a detail panel (thumbnail, text, then the Actions grid or the audio bar). Library, History and
Subscriptions add a left side list. `Enter` opens an action menu, the backtick key a page picker, `Ctrl+D` the debug log, `,` the Settings page ([configuration.md](configuration.md)). Four themes; a change shows at once on every open page.

A list page is as many videos as fit the window, so a page never scrolls: `h`/`l` show the next ones. Each video takes about 4 rows, a little more
or less (3 at least) so that a full page ends at the bottom edge. Resizing the window, the filter bar and the debug log change how many fit; the
selected video stays selected. Titles and metadata are cut with `…`, never wrapped.

While incognito (`Ctrl+N`) the header reads "Incognito" and the header and footer are tinted.

## How it works

`MainScreen` composes the widgets and takes its behaviour from mixins ([architecture.md](architecture.md)). `VideoListPanel` holds pages,
filter, marks and footer and never fetches; `pagination.py` works out the pages for the height there is. Moving the cursor paints basic fields at once, then loads details and the thumbnail in workers (for a local file, ffprobe and ffmpeg instead of YouTube).
`ActionBar` shows what the screen's `panel_hints()` says applies. `layout.py` and `theme.tcss` set the widths and the narrow layout.
`looks.py` says which list and detail panel the `look` and `pageless` settings mean; `LookSwitchMixin` swaps them in place, with the same rows and
selected video, when Settings closes.

## Code

`src/tui/screens/main_screen.py`, `src/tui/screens/mixins/list_nav.py`, `src/tui/screens/mixins/detail_focus.py`, `src/tui/screens/mixins/item_actions.py`,
`src/tui/pagination.py`, `src/tui/widgets/list_pages.py`, `src/tui/widgets/video_list.py`, `src/tui/widgets/row_markup.py`, `src/tui/widgets/action_bar.py`, `src/tui/widgets/detail_panel.py`, `src/tui/theme.tcss`. Mirrors under `docs/code/`;
decisions in `docs/decisions/ui.md`.

## Rules that must hold

| Rule | Test |
|---|---|
| The UI thread never blocks on the network or on large file work. | none yet |
| Text from outside (titles, errors) is escaped before it is parsed as markup. | `test_list_row_shows_the_title_text`, `test_list_row_shows_the_age_text_youtube_sent`, `test_notice_text_with_brackets_is_shown_literally`, `test_an_unexpected_error_text_with_brackets_is_shown_as_text` |
| A list page fits its list exactly: no scrolling, no row cut off, no wrapped text. | `test_every_page_is_exactly_what_is_on_screen`, `test_history_pages_with_day_headers_fit` |
| A change of height keeps the selected video, the marks and every loaded row, and fetches nothing. | `test_resizing_keeps_the_selected_video_the_marks_and_every_row`, `test_a_resize_near_the_end_of_home_does_not_fetch` |
| A theme change restyles the pages underneath Settings too. | `test_a_theme_change_restyles_this_page_and_the_one_underneath` |
| A key that cannot act says why. | `test_transport_keys_say_nothing_is_playing`, `test_youtube_actions_answer_with_a_reason_and_are_hidden_from_the_menu` |
| Keys are defined in `src/tui/keymap.py` only ([keybindings.md](keybindings.md)). | none yet |

## Limits

- At 80x24 the Actions panel fits about 8 entries; entries that do not fit end in a `…` cell.
- A list under 3 rows high shows one video and no day headers.
- The look in Windows Terminal is not checked.

## How to check it

`src/tests/unit/test_pagination.py`, `src/tests/unit/test_row_markup.py`, `src/tests/tui/test_page_fit.py`, `src/tests/tui/test_layout_audit.py`, `src/tests/tui/test_screen_layout_audit.py`, `src/tests/tui/test_row_actions.py`, `src/tests/tui/test_markup_escaping.py`, `src/tests/unit/test_theme_wiring.py`.
