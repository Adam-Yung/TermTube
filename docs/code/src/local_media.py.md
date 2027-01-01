# src/local_media.py

Details and thumbnails of local files for the Local tab, through the managed `ffprobe` and `ffmpeg` at `plat.tool_path()`. A PATH copy
is never used (AGENTS.md); without the managed tools a row has no details and the thumbnail placeholder.

- **Callers.** `DetailFocusMixin._local_detail_worker` (`focus` group, highlighted row only) calls `details`; `LocalTabMixin._local_lengths_worker` calls `length` for each file on the page in view; `ui/thumbnail.py`
  `_resolve_local_thumb` calls `thumbnail` from the `thumb` worker when no image of the same name sits beside the file. Both run on
  worker threads; each tool call has a timeout (10 s probe, 15 s frame), so a slow or network disk cannot hold a worker forever.
- **Probe cache.** In memory, 256 entries, keyed by the row id (which changes with size and mtime). It is shared by all three callers, so a file is read once whoever asks first. Failures are not cached.
- **Thumbnail order.** Embedded cover art (`attached_pic` stream) first, then a frame. ffmpeg's `thumbnail` filter picks the most
  representative of 50 frames from 10% into the file. Frames are scaled before the filter, which holds all 50 in memory. A frame that is nearly one flat colour (grey-level deviation under 8) is
  replaced by one from 30%, then 50%; when all are flat the last one stays. Audio without art has no thumbnail. The JPEG goes to `<dest>.part` and is renamed, so a killed ffmpeg leaves no half image.
- **Hostile names.** Inputs and the output are passed as `file:<path>`: a name with a colon, a leading dash or a URL shape is still
  read as a file. No shell is involved. Every description line (tags, codec names) goes through `local_files.clean`, so an
  escape sequence in a tag never reaches the terminal.
