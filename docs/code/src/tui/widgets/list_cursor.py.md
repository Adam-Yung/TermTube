# src/tui/widgets/list_cursor.py

Cursor movement and the messages `VideoListPanel` posts (`Selected`, `Activated`, `PageChangeRequested`). A click on the highlighted row activates; on another row it only moves the highlight. `cursor_first` and `cursor_last` go by the video rows, so they skip day headers.

`_point_at` moves the cursor to a clicked row; it is a method of its own because a subclass cannot replace a message handler.

Reviewed: 77a96ed6
