# src/tui/screens/watch_command.py

Builds the foreground player's mpv command. Resolved URLs are passed directly with `--no-ytdl` (a second URL is the audio file); without URLs mpv resolves the page URL with the format only, never browser cookies.

`VideoCommand` is the `build_cmd` of `run_mpv_with_retries`: from attempt 2 it asks for fresh URLs and keeps the previous ones when there are none. A local file has no `refresh`.

- A local file played directly gets `player.source_args` (`--access-references=no`), see `player.py.md`.

- With `--debug` the command ends with `player.log_args`, which overrides the `--msg-level=all=no` above it, so a window that never opens leaves a reason in a file.
- `--hwdec`: `vaapi,nvdec,vdpau` on Linux (every vendor's decoder, mpv skips those the machine lacks; only `vulkan` is left out, because mpv cannot exclude one decoder from `auto-safe`), `auto-safe` elsewhere. On Linux `auto-safe` picked `vulkan` first, and on an NVIDIA GT 1030 with driver 580.178 (Ubuntu, Wayland) it decoded VP9 1080p as corrupt blocks that looked like pixelation; `nvdec` and software decoding of the same stream were clean (decision `2026-12-01`). A list falls through to software when none initialises. mpv decodes in software by default. Measured on an M1 Pro, hardware decoding took 1080p H.264 and VP9 from about 35% of a core to 4%, and 4K VP9 from 75% to 6%. It overrides a user's `mpv.conf`; a codec the chip cannot decode still falls back to software, which is why `streams.codec_sort` avoids AV1.
- `format_sort` repeats that order for mpv's own yt-dlp hook, used when no URL was resolved. It goes through `--ytdl-raw-options-append` because the list option itself splits at commas.
