# src/tui/screens/mixins/look_switch.py

Main, channel and queue screens build their panels through this mixin and compare the look again on every `ScreenResume`, which is what closing
Settings sends. So Settings knows nothing about screens, and a screen further down the stack changes when it is next shown.

- The new panel has the old one's id, so the old one is removed before the new one is mounted. Both happen in one `batch_update`.
- A worker that is filling the list holds the panel object it started with. Its rows would go to the removed panel, so while one of
  `_LIST_WORKERS` runs (or the list is loading) the view is loaded again through `_reload_list`; otherwise the rows are adopted.

`_CARDS = False` on a screen (the queue page) means that it has no Modern look and shows Classic instead.

When the look is unchanged the resume still reflows the list, because the card size is a setting too; the panel keeps its selection.
