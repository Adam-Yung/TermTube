# src/library.py

Data for the Library page: a slim index of the `.info.json` sidecars yt-dlp writes next to each download in `video_dir` and `audio_dir`,
plus deletion of a row's files. Walking and parsing the folders is `src/library_scan.py`. Callers: the library feed loader and the Library removal handler (`all_entries`, `safe_delete`, `forms`,
`form_sizes`, `total_size`), the download modal (`refresh` / `finish_download` after a download), the detail panel and list rows.

## The index

`INDEX_PATH` (`library.json` in the cache dir, a `JsonStore`, version 1) maps `sidecar path -> {mtime, size, entry}`. `entry` is slim: id,
title, uploader, channel, channel_id, duration, upload_date, view_count, webpage_url, tags, thumbnail URL and `description` cut to 500
characters. Never `formats`. It reuses `history.slim` for the common fields, so there is one slimming helper.

`all_entries` rebuilds with `library_scan` (one walk per root; unchanged sidecars are not read; records of vanished sidecars drop out).

## Cache

`all_entries` also keeps the built list per `(video_dir, audio_dir)` and returns it while `library_scan.dir_mtime` (newest mtime over the directories of
each tree) is unchanged. `invalidate_cache()` drops the list; the index still saves the parsing. `refresh(paths)` takes the media files a
download finished, parses only their sidecars into the index and drops the list. `_lock` serializes rebuilds; call from a worker.

## After a download

`normalise_thumbnail(media)` makes the thumbnail yt-dlp wrote a JPEG named after the media (PIL converts webp and png; if conversion fails
the original stays). `finish_download(paths)` normalises, calls `refresh` and returns the slim entry (with `_local_path`, `_thumb_path`) for
the modal to pin in the cache.

## Older downloads

`_fill_in` runs on each entry of a rebuild and does its work once per sidecar: it converts a `.webp` thumbnail to `.jpg` and writes the missing
`.description` from the sidecar (the index holds only 500 characters, so the file is read again). The index record is then marked `filled`,
unless a write or conversion failed: then the next rebuild tries again, and no half-written file is left.
Nothing here is versioned: it only adds what is missing, and older versions read the result. A description the user deletes stays deleted.
A sidecar that yt-dlp rewrites is parsed anew and filled again, without overwriting.

## Deleting

`safe_delete(entry, roots, which)` with `which` in `video | audio | both` returns a `DeleteResult` (`removed`, `failed` as
`(path, reason)`, `freed`). Per form it removes the media, its `.info.json` and `.description`, and images/subtitles with exactly that stem (`stem.jpg`,
`stem.en.vtt`). A row whose media is missing (`_missing_file`) deletes its sidecar group whatever `which` is. If another media file with the same stem survives in the same folder
the form's sidecar and extras are kept. Every path is checked by `_refusal`: no `..`, inside a configured root, no symlink anywhere below the
root; refusals land in `failed` and nothing else is touched. A path that is already gone is skipped silently. Afterwards the sidecar records
leave the index and the list is invalidated. Files are removed outright (no trash); undo never brings them back.

`kinds`, `of_kind` and `counts` define the rail collections (Videos = has a video file, Audio = has an audio file, so a merged row is in both). `attach_local(rows, library_entries)` copies the download state onto playlist rows (`_dl` = `video`/`audio`/`both`/`""` plus the `_local_*` fields playback and the detail panel read); a row whose file is missing counts as not downloaded.

- `attach_local`: an item added from the Local tab (local id with `_local_path`) gets no `_dl` badge but its own `_local_type` one, and `_missing_file` when the path is gone (one `os.path.exists` per such item).
