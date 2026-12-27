# src/tui/looks.py

Which widgets a screen shows its list and details with. `current(config)` turns the two settings `look` and `pageless` into one name; `PANELS`
maps the name to a list panel and a detail panel. A name without an entry reads as Classic, so a config from a newer version still starts.

`current(config, cards=False)` never answers Modern: the queue page asks that way (`_CARDS` on the screen), because its order needs a list.

To add a look: subclass `VideoListPanel` (and `DetailPanel` if the details change shape), add the pair to `PANELS`, and style it under the screen
class `-look-<name>`. What the panel holds must stay in the fields listed in `list_pages._HELD`; a look that keeps its own copy of the rows
loses them when the user changes looks. Decision: `docs/decisions/ui.md` (2026-12-26). Tests: `src/tests/tui/test_look_switch.py`.

`pageless` counts only under Classic and only as a literal `true`; it picks `widgets/pageless_list.py`.
