# src/tui/screens/mixins/search_tab.py

The Search tab and the `s` key's two meanings (search order; local history order). State is created by `_init_search_tab`; `main_screen.py.md` describes the behaviour.

`action_search` opens the Local fuzzy search instead of the YouTube dialog when the Local tab is current.

Cancelling the search dialog must not touch `tabs.active`: re-activating the current tab reloads its list.

`_open_search_dialog` returns to the current search first, so the box sits over its results. That goes through `_return_to_search`, which pushes nothing: a push of the same query would overwrite its incognito flag and let a private search reach the disk cache (`H`/`L` did that).

A search is pushed with the incognito flag of the moment it was submitted.
