# src/tui/keymap.py

The only place key bindings are written in code. `MainScreen` and `ChannelScreen` splice the lists into their `BINDINGS`
(`*keymap.LIST_NAV, *keymap.PLAYBACK, *keymap.ITEM_ACTIONS`), so the two screens cannot drift. The prose map, the design rules for
choosing keys, and the history of the first keymap are in `docs/features/keybindings.md`. The video
player's keys are in `src/tui/screens/watch_modal.py`, not here.

## Rules

- `ROW_ACTIONS` is the one list of actions on the highlighted row (icon, menu text, short panel label). The Enter menu and the Actions panel are built from it; `key_of(action)` reads the key from the bindings (all lists), so the letters are written only there. `PANEL_TOOLS` is the ordered list of non-row tools the Actions panel can show (`tool_hints` picks those a screen says apply).

- All bindings are `show=False`. The footer is the custom action bar (`src/tui/widgets/action_bar.py`).
- `SEARCH` and `GLOBAL` (`,` settings, `q` queue, `?` help) are shared by `MainScreen` and `ChannelScreen`, so the channel page answers them too. `APP` (`Ctrl+C` quit) is bound on `TermTubeApp` with priority, so it works from every screen, dialog and text field. `QUEUE_PAGE` is `QueueScreen`'s own keys. `MainScreen` puts `r` Refresh between `SEARCH` and `GLOBAL` to keep its footer order.
- Action names resolve to `action_<name>` on the screen: navigation to `ListNavMixin`, playback to `ItemActionsMixin` (which calls `app.audio`), item actions to the
  screen or its mixins. A binding whose action does not exist fails only when the key is pressed.
- Seek and percent bindings carry arguments in the action string (`audio_seek(-5)`, `audio_seek_pct(30)`).
- Textual names `[ ] { }` as `left_square_bracket`, `right_square_bracket`, `left_curly_bracket`, `right_curly_bracket`. The literal
  characters do not bind.
- `FOCUS_RECLAIM_KEYS` is not a binding. `ListNavMixin.on_key` uses it to move focus back to the list when one of these keys arrives
  while focus sits on the tab bar, because DOM changes can leave it there. Keep it in step with `LIST_NAV`.
- `FILTER` (`f`) is shared by both screens; `LIST_TOOLS` (`m`, `M`, `D`, `u`) is `MainScreen` only; `CHANNEL_PAGE` (`s` sort, `r` reload, `i` description) is `ChannelScreen` only and, unlike the rest, shows in the footer. `tests/unit/test_keymap.py` checks that every key here appears in the help screen and in `keybindings.md`.
- Adding a key also means the help screen, the action bar hints and the feature doc (`AGENTS.md`).
- `CHANNEL_PAGE` also holds the channel page's `B` (follow locally) and the playlist keys `P` `E` `S`; `HOME` (`Z`, show or hide played videos) and `SUBSCRIPTIONS` (`F`, the local Following list) is spliced into `MainScreen` only.
- `HISTORY_KEYS` (`I` import YouTube rows into local history) is `MainScreen` only; it only hints outside the YouTube source.

- `APP` holds `Ctrl+C` and `Ctrl+N` (incognito). Both are priority bindings so they work over dialogs and inputs.

`CARDS` is bound on `CardGrid`, not on a screen: it takes `h` `j` `k` `l`, the arrows and the page keys only while the cards of the Modern look have the focus, and Classic never sees it.

- Each `RowAction` has a `group` (play, save, go); `group_of(key)` is how the framed Actions box lists keys by purpose.

`INFO_BOX` holds the keys of a focused box about the video; they come before the screen's while it has the focus.
