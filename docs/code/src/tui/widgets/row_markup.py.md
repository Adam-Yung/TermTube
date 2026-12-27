# src/tui/widgets/row_markup.py

`row_markup` handles five row kinds: channel (Subscriptions), playlist, Local folder (`_is_folder`, `📁 FOLDER`), library or local file (badges from `_local_type`/`_has_audio`) and video. The `_is_*` and `_local_*` keys are set by the loaders and `library.py`.

A row flagged `_missing_file` shows a red `⚠ file missing` badge instead of the video/audio badge.

`set_playing(id)` badges that row as now playing (the queue page); it is a panel attribute, not an entry key, so nothing leaks into the cache.

A row with `_yt` (account list) or `source == "yt"` (imported into local history) shows a `YT` badge after the download badges.

History rows (records with `resume_s`, `plays`) add `▶ 2:05 / 10:00` (where playback resumes, over the length) and `×N` (plays, from the second) to the meta line. Both come from fields already on the row, so a list of thousands pays two dict lookups per row.

Rows with `_dl` (playlist items) show a download badge: `⬇ video`, `⬇ audio`, `⬇ both` or `☁` for stream only.

Badge priority is the order of `_badge_key`: playing, missing file, playlist, download state, local form, YouTube.

Every text from outside is escaped here, the age YouTube sends (`published_text`) included.

**Never wrapped.** `row_markup` gets the width and height of the text and returns no more lines than that, none wider: the row height is fixed, so a wrapped line would hide the next one. The title is cut with `…` and takes a second line only from 5 rows on. The metadata line drops whole fields, least useful first (`_Field.rank`), and is cut only when one field is left. Separators are narrower below 56 cells. Widths are terminal cells (`fmt.clip`), so wide characters count as two.

`label` ends the title line at the right edge (a day in the list without pages); the title is cut to make room. `quiet` dims the channel of rows that
stand without a gap, so that titles are what the eye finds. Cell widths are cached: the same texts are drawn again on every step.
