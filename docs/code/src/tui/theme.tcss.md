# src/tui/theme.tcss

The app stylesheet (`App.CSS_PATH`). Crimson is the base; amber, ocean and midnight are overrides under `App.theme-<name>`, toggled by the Settings page.

- Every themed selector appears once per theme with only the accent, header and highlight colours changed. A new themed widget needs a rule in all three blocks.
- Every modal is centered by the one `ModalScreen { align: center middle; }` rule. Every dialog box carries `class="dialog"` (`height: auto`, at most 90% of the screen each way, `min-width: 36`, scrolls when it must); a list inside it carries `dialog-list` (`max-height: 50vh`, so the title and hint always stay in the box). A new modal sets those two classes and only its width and colours by id. Layout rules: `docs/decisions/ui.md` (2026-11-18).
- Titles, hints and list items share rules by comma-grouped selectors. Add a new modal id to the groups rather than a new block.
- Rich markup colours (in `video_list.py`, `action_bar.py`, `help_screen.py`, `download_picker_modal.py`) cannot read this file; they check the app class instead.
- `ThumbnailWidget`, `PageIndicator` and `ActionBar` carry their own `DEFAULT_CSS`: this file holds only what differs from it, never a copy; the help screen is styled here only. `#thumbnail-area` has no height cap here: `DetailPanel.fit` sets it (video info first, then the Actions panel, the thumbnail gets the rest and hides when under 6 rows).
- Columns on the main screen: the rail is `24` cells, the list `9fr` (min 40), the detail panel `11fr` (min 30), so the three never add up to more than the screen. Screens carry `-narrow` under 100 columns (`src/tui/layout.py`, set through `App.HORIZONTAL_BREAKPOINTS`): tab padding of one cell after the label so all seven tabs fit 80 columns (two cells a side above 100 columns fits 100), and on the channel page the info column is hidden. `#list-breadcrumb` is one line with an ellipsis. `#list-view` does not scroll and its rows have no margin or vertical padding: `VideoListPanel` gives them heights that fill it. A new bar in the panel, or a taller one, must be counted in `ListPagesMixin._list_height`.
- Notifications: `ToastRack` and `Toast` (Textual's own widgets, no ids in Python) are styled at the end of the file; `Toast.-information` takes the theme accent per theme, `-warning` and `-error` are fixed. Decision: `docs/decisions/ui.md`. `run_test` hides toasts unless called with `notifications=True`.
- Textual component classes (`.bar--bar`, `.footer-key--key`) never appear in Python; they are not dead.
- Every id and class here must appear in `src/**/*.py`, and every type selector must name a real widget (`Scrollbar` is not one: Textual styles scrollbars through `scrollbar-color`); remove a rule with the widget that owned it. `src/tests/unit/test_theme_wiring.py` checks this.

`QueueScreen` (`q`) uses `#queue-main`, `#queue-center`, `#queue-video-list`, `#queue-hint` and `#queue-detail-panel` (`-narrow` shifts width to the detail column). `NameModal` and `YtdlpUpdateModal` take their ids from the playlist and image-warning groups.

The Settings page keeps all its rules in one block at the end of the file, theme overrides included. The bright cursor belongs to the pane with
the keys (`:focus`); `#settings-menu` selectors repeat it because the id rule for the open section would win otherwise. `#settings-menu` and
`#settings-list` are `width: 100%`: as `1fr` they would also give up the search field's margins.

`App.incognito` tints the header and footer while incognito is on; it is the only sign on pages without a header.

`.-look-pageless` drops the right border of the lists, where `PositionRail` stands instead, and gives the rail its accent in each theme.

The Modern look is the section at the end, under `Screen.-look-modern` and the `Card*` types. The information area has a share of the height with a floor and a ceiling and never depends on its text, or the cards would move with the cursor.

Reviewed: 4d72121d one rule lets the narrow Modern bar grow for a question; layout rules hold
- Modern under `-inspector`: `CardInfo` docks right with framed boxes. `#card-info` has a fixed height, About and Comments share
  the rest 1:2, the keys take 30% (6 to 12 rows). No height follows the text.

The boxes about a video keep a gutter for their scrollbar, so it appearing rewraps nothing; the focused one has a bright frame.
The focused frame is named by each box's id: a type selector would lose to the id rules that draw the unfocused frames.
