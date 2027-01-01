# src/ui/thumbnail.py

Everything about thumbnail files, with no Textual dependency: find or download a JPEG, validate it, render PIL half-block ANSI art for
terminals where `textual-image` is unavailable. Callers: `src/tui/thumb_loader.py` (worker threads), `src/flat_entries.py` (`best_thumb_url`),
`src/tui/app.py` (pruning). Decisions: `docs/decisions/thumbnails.md`.

## Rendering paths

1. `textual-image` (Kitty or Sixel) draws the cached JPEG. This module only supplies and validates the file.
2. `render_pil_halfblock`: one terminal cell is two pixel rows (`▀` with foreground = top pixel, background = bottom pixel). Needs a
   24-bit color terminal.
3. Placeholder text, when no image can be had.

## Files and caches

- JPEGs: `THUMB_DIR/<video_id>.jpg`, shared with `Cache`. `ensure_thumb_jpeg` resolves in order: disk, a thumbnail yt-dlp wrote next to a
  downloaded file (library entries; copied into the cache), then network via `thumbnail_http.download_thumbnail`. The bytes go to a part file that takes the final name only when PIL can decode them
  (`validate_thumb`), so a failure leaves nothing that looks like a hit and nobody reads half a file. `insecure` is plumbed from `config.insecure_thumbnails` through `thumb_loader`.
- A local file's id gets a `.2` in its file names (`_cache_name`), so frames cached by an older version are made again. Change the
  suffix when the way a local frame is picked changes. The row id itself stays: history and resume points follow it.
- `<video_id>.card.jpg`: the small picture of a card in the Modern look (`card_picture`, `small_thumb_url`: YouTube's 320x180 file, or an avatar at 176
  pixels). It never takes the place of the large file, which the detail panel needs sharp; when the large file is there, a card uses that.
- Rendered art: `CACHE_DIR/rendered/<id>_<cols>x<rows>_pil.ansi`, so a re-render at the same panel size is a file read. Pruned by
  `prune_old_rendered` (age, then count, through `plat.prune_dir`) from housekeeping.
- `validate_thumb` fully decodes the image. An HTML error page saved as `.jpg` otherwise reaches `textual-image` and renders as garbage.
- Channel avatars pass `url=` and use the channel id as `video_id`; the cache path is shared with video ids.

## Threading

`ensure_thumb_jpeg`, `download` and `render_pil_halfblock` block on disk and network. Call them from a worker thread only. Nothing here
takes a lock; two workers racing on the same id both download, each to a part file of its own, and the last rename wins with identical content.

## `best_thumb_url` and the id-derived fallback

Order: the extractor's `thumbnail`, the last JPG in `thumbnails`, then `https://i.ytimg.com/vi/<id>/mqdefault.jpg` built from an
11-character video id. The last rung needs no yt-dlp or InnerTube call, so rows that carry only an id (history, playlists, queue) get a
thumbnail. Channel rows (`_is_channel`) and placeholder ids (`__playlist__…`) never match. The CDN returns a generic grey image, not a
404, for a deleted video; `validate_thumb` accepts it. Source ladder: `docs/features/sources.md`.

A Library entry's `_thumb_path` (from the index) is the first local source in `_resolve_local_thumb`; it is copied into the thumbnail cache, so a downloaded item never needs the network.

- Local file rows (`local_files.is_local_id`): after an image of the same name, `_resolve_local_thumb` asks `local_media.thumbnail` (cover art, then a frame) to write the cached JPEG; `download` refuses local ids, so no thumbnail host is ever asked about a local file.

`set_private(True)` (incognito) sends new thumbnails and rendered art to `<cache>/incognito/<pid>`; images already cached are still read.
Turning it off keeps the files, because the image widget re-reads its path on redraw. `discard_private()` removes them on every exit path
(unmount, `atexit` and the forced exits, which end in `os._exit`) and then points private paths under the null device, so a late worker cannot
recreate the directory. `sweep_private()` at app start removes what a killed session left, skipping live processes (on Windows it removes all).
