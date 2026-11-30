# src/tui/screens/watch_decoding.py

One warning in the video player when mpv decodes on the processor, so that stutter has a stated cause. Part of `watch_modal.py`'s poll.

- `hwdec-current` and `video-format` are asked after the first reported position. Both are missing until the decoder has started, so up to five polls are tried; a file without video never answers.
- `hwdec-current` is `"no"` for software decoding. Image codecs are ignored: they are an audio file's cover art.
- A lock covers each look: a slow poll can overlap the next, and the warning must not appear twice.
- The answer is written to the debug log either way.
- `software_notice` picks the remedy: turn off `prefer_av1` for AV1 when it is on, otherwise a lower quality, and on Linux also `termtube --update`, which re-checks the linked mpv (`../../linux_mpv.py.md`).
