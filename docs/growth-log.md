# Growth log

A line per change that adds more than 300 net source lines.

- 2026-11-28 +396: de-slop of src/tui split six files over 400 lines; the new lines are imports and class contracts
- 2026-11-28 +648: de-slop of src split files over 400 lines and replaced nested functions with named ones; the new lines are imports, signatures and class contracts
- 2026-11-28 +546: the Local tab: folder listing and delete (`local_files.py`), ffprobe/ffmpeg details and thumbnails (`local_media.py`), its mixin, the local-id guards in the network modules, and the review fixes (mpv references, encodable paths, MPEG-TS sniffing)
- 2026-11-30 +634: the demo stage (`scripts/demo/`: fictional catalog, network fakes, pixel-art thumbnails, recording script) and its tests; it is data and replacements, not app code
- 2026-12-09 +429: the Local `/` search (recursive walk, own fuzzy matcher, search prompt, shared prompt base) with its tests and the hidden-files setting; about half of it is tests
- 2026-12-26 +403 (ui): list pages cut to the window's height: the page arithmetic (`pagination.py`), the panel's held list split off (`list_pages.py`) and row text that never wraps
- 2026-12-26 +451 (ui): Classic without pages: the window arithmetic (`sliding.py`), its list (`pageless_list.py`) and rail; the paged list only gained hooks
- 2026-12-26 +1446 (ui): the Modern look: a grid of thumbnail cards with its arithmetic, picture queue, half-block, kitty and sixel drawing, keys and information area; no other code could draw many pictures without holding up the UI thread
- 2026-12-27 +398 (ui): the framed column beside the Modern cards and its comments: a new request and parser (`innertube_comments.py`), the dwell and worker for it, and keys listed by purpose; nothing read comments before; then the Card size setting (comfortable or compact)
