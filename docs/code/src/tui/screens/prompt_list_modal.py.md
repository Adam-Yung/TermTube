# src/tui/screens/prompt_list_modal.py

The shared shape of `SearchModal` and `LocalSearchModal`: an input, up to eight rows under it (`#search-suggestions`, the ids the
theme styles), Up/Down to highlight, Esc to cancel. A subclass sets `STRINGS` (a `strings.json` group with `title`, `placeholder`, `hint`),
keeps `_candidates` (the values it can return), and implements `_opened`, `_typed_value` (what Enter returns with no row highlighted) and
`_row_text` (a Rich `Text`, never markup). `_submitted_value` is the one place Enter decides; a subclass may override it. The base owns `_selected`; a subclass that rebuilds `_candidates` must reset or keep it.
