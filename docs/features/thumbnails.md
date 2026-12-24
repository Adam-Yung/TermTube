# Thumbnails

> Verified: 2026-11-29 19:03 · Sources: `src/ui/thumbnail.py`, `src/thumbnail_http.py`, `src/tui/thumb_loader.py`, `src/tui/widgets/thumbnail_widget.py`
> State: built
> Serves: `ui`
> Owns: `src/ui/thumbnail.py`, `src/thumbnail_http.py`, `src/tui/thumb_loader.py`, `src/tui/widgets/thumbnail_widget.py`, `src/tui/screens/image_warning_modal.py`

## What it does

Every video row shows a thumbnail in the detail panel, in one of three ways, chosen once at startup:

1. **Real image** through the terminal's graphics protocol (Kitty or Sixel; kitty, WezTerm, foot, iTerm2, Windows Terminal) using `textual-image`.
2. **Half-block colour art** (`▀` with a foreground and background colour: two pixel rows per cell) made with Pillow. Needs a 24-bit colour terminal.
   This is what every other terminal gets, and what tmux gets (pixel images flicker through tmux, so they are off there; `MYYOUTUBE_IMAGES=1` forces them on).
3. A **placeholder** when no image can be had (offline, removed video).

If your terminal reports no image support, a one-time dialog says so; "Never show again" sets `thumbnail_warning_dismissed`.

The `thumbnail_format` setting (Settings `,`): `auto` (default) uses a real image where the terminal supports it; `symbols` always uses half-block art, even in
a terminal with image support (useful if its graphics render badly). The change applies from the next thumbnail shown.

Local file rows never ask a host: their image is the one of the same name beside the file, else `local_media.thumbnail` (cover art, then a frame) writes the cached JPEG ([local-files.md](local-files.md)).

## How a thumbnail arrives

Pausing on a row starts a worker that resolves the image, in order: a copy already on disk, a thumbnail saved next to a download (at download completion it is converted to `<name>.jpg`, and the Library index records it as `_thumb_path`, so a downloaded item never needs the network; the download is also pinned in the playlist thumbnail cache that pruning skips), then a
download from `i.ytimg.com` (the URL is derived from the video id when a row has none). The JPEG is validated, cached on disk, and rendered or
handed to the widget. Moving the cursor again discards a stale result; a screen closed meanwhile is ignored. Channel avatars load the same way.

Some networks (TLS-inspecting proxies) fail certificate checks for `i.ytimg.com`. By default the thumbnail then stays a placeholder. Setting
`insecure_thumbnails: true` allows one retry without verification, for these public images only. Downloads are limited to 2 MB, http(s) URLs, and files PIL can decode.

Code: `src/ui/thumbnail.py`, `src/tui/thumb_loader.py`, `src/tui/widgets/thumbnail_widget.py`; decisions in `docs/decisions/thumbnails.md`.

## Rules that must hold

| Rule | Test |
|---|---|
| Fetch and render happen in a worker; a result for a row the cursor left is dropped. | `test_a_result_for_a_row_the_cursor_left_is_dropped` |
| Unverified TLS is used only with `insecure_thumbnails: true`, for public images only. | `test_ssl_failure_gives_up_by_default`, `test_insecure_thumbnails_config_is_strict` |

## Limits

- Image thumbnails on Windows and Linux terminals are not verified.

## How to check it

`src/tests/unit/test_thumbnail_download.py`, `src/tests/unit/test_thumbnail_files.py`, `src/tests/unit/test_thumbnail_mode.py`, `src/tests/tui/test_thumbnail_teardown.py`.
