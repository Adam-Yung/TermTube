# src/tui/widgets/card_info.py

The information area of the Modern look. `CardInfo` is a `DetailPanel` without a picture (`HAS_PICTURE = False`, so none is loaded for
it). Under 130 columns it sits under the cards as one text: title, facts, file and playlist line, description. From 130 (`-inspector`)
it stands beside them as frames: Video, About, Comments and the keys. Heights come from the stylesheet, never from the content, so
details and comments that arrive late move nothing; each frame is an `InfoBox` (`info_box.py`) that scrolls what does not fit. A new video
starts them at the top. Comments has no frame on a row that can have none (channel, playlist, folder,
live, local file) or in a column under 33 rows; About takes the room.

`CardBar` is the `ActionBar` beside it, or under it in a narrow window, with as many rows as the stylesheet gives. In fewer than four rows the
player shows its time in the title line. The question before a removal takes the same place, and in a narrow window as many rows as it needs
(`-asking`), so that its answers are never cut off. The channel of the playing track follows its title where the line has room. Tests: `src/tests/tui/test_modern_look.py`.
In the framed column the keys are rows by purpose in one set of columns (`_key_grid`), as many as the width allows, each as wide as its
own widest entry. The player's keys take two lines there.

`_fill` writes under the comments that more are loading or could not be; `on_info_box_near_end` asks for the next page.

After a paint, a box that has the keys and no longer anything to scroll gives them back to the videos; nothing else is moved.

A cached player reply counts as answered even when the description is empty. Returning to that card starts no worker to clear a loading message.

Modern provides the title markup to the shared player renderer. The short layout includes the time there even when resizing a paused track.
