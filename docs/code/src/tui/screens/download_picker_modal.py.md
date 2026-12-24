# src/tui/screens/download_picker_modal.py

Two-step picker: video or audio, then quality. Dismisses `(type, format)` or `None`. Esc on step 2 returns to step 1; Esc on step 1 cancels. Quality lists come from `src/downloads.py` (`QUALITY_CHOICES`) plus a local audio list. The accent colour is `action_bar.THEME_COLORS` for the app's `theme-*` class, because list labels are Rich markup and cannot use the TCSS theme.

Reviewed: 5cc0e4cd

Both steps set `index = 0` after filling the list: an appended list has no highlight and ignores Enter.
