# src/tui/wheel.py

A trackpad sends dozens of wheel events for one short swipe, and a row of cards is a third of the screen, so one row for each event
flies through the list. `WheelSteps` moves for every few events of one direction. The first event after a pause or a change of
direction moves at once: a mouse sends one event a notch, and a notch that does nothing reads as broken.

The list without pages and the card grid count with it (`SlidingList.wheel`). Scrolling containers are Textual's, so the same
setting reaches them as `App.scroll_sensitivity_y` (`TermTubeApp.apply_scroll_speed`, at start and when the setting changes).
Terminals do not say which device sent an event, so there is no separate mouse setting. Tests: `src/tests/unit/test_wheel.py`.

Reviewed: cb14ef6e Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
