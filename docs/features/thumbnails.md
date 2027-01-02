# Thumbnails

> Verified: 2027-01-02 03:38 · Sources: `src/ui/thumbnail.py`, `src/thumbnail_http.py`, `src/tui/thumb_loader.py`, `src/tui/widgets/thumbnail_widget.py`
> State: built
> Serves: `ui`
> Owns: `src/ui/thumbnail.py`, `src/thumbnail_http.py`, `src/tui/thumb_loader.py`, `src/tui/widgets/thumbnail_widget.py`, `src/tui/screens/image_warning_modal.py`

## What it does

The selected video shows a thumbnail in the detail panel (in the Modern look every video on the page shows one on its card), in one of three ways, chosen once at startup:

1. **Real image** through the terminal's graphics protocol (Kitty or Sixel; kitty, WezTerm, foot, iTerm2, Windows Terminal) using `textual-image`.
2. **Half-block colour art** (`▀` with a foreground and background colour: two pixel rows per cell) made with Pillow. Needs a 24-bit colour terminal.
   This is what every other terminal gets, and what tmux gets (pixel images flicker through tmux, so they are off there; `MYYOUTUBE_IMAGES=1` forces them on).
3. A **placeholder** when no image can be had (offline, removed video).

If your terminal reports no image support, a one-time dialog says so; "Never show again" sets `thumbnail_warning_dismissed`.

The `thumbnail_format` setting (Settings `,`): `auto` (default) uses a real image where the terminal supports it; `symbols` always uses half-block art, even in
a terminal with image support (useful if its graphics render badly). The change applies from the next thumbnail shown.

Local file rows never ask a host: their image is the one of the same name beside the file, else `local_media.thumbnail` (cover art, then a frame) writes the cached JPEG, under a name that changes when the frame choice does, so older frames are made again ([local-files.md](local-files.md)).

## Pictures on the cards of the Modern look

A card asks for YouTube's 320 by 180 picture (about 10 KB) and keeps it as `<id>.card.jpg`; if the larger one of the detail panel is on disk it is used instead.
A card shows the 16:9 part of its file, so the black bars of a 4:3 one go. A sixel on a cut-off card is made for the rows that show, since a terminal cannot clip one.
The page on screen comes first, then the next page, four at a time. Pictures on disk start at once. Missing pictures wait for the page to stay
open for 0.15 s. Moving inside that grid keeps the timer running. Leaving the page drops its waiting requests. `src/tui/card_pictures.py` decides this and `src/tui/card_art.py` draws, both in worker threads. The cache keeps 1200 pictures for 7 days.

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
| Classic resize uses one screen debounce. | `test_resize_reaches_the_screen_debounce_without_a_second_timer` |
| Fetch and render happen in a worker; a result for a row the cursor left is dropped. | `test_a_result_for_a_row_the_cursor_left_is_dropped` |
| Unverified TLS is used only with `insecure_thumbnails: true`, for public images only. | `test_ssl_failure_gives_up_by_default`, `test_insecure_thumbnails_config_is_strict` |
| Card pictures: at most four at a time, this page first, nothing for a page that was left, nothing asked for twice. | `test_this_page_first_then_the_next_a_few_at_a_time`, `test_a_page_that_was_left_is_not_loaded` |
| A step within a grid keeps pending pictures. Clearing the grid cancels them. | `test_a_step_on_the_same_grid_leaves_its_picture_requests_alone`, `test_leaving_a_grid_cancels_its_pending_pictures` |
| Slow disk pictures are drawn once. A failed attempt can use a new address. | `test_a_disk_picture_still_being_drawn_at_dwell_is_made_once`, `test_a_new_address_during_a_missing_picture_gets_a_turn` |
| Moving the cursor sends no picture again; a dialog is never drawn over by one. | `test_a_cursor_move_sends_no_picture_again`, `test_a_dialog_covers_pictures_and_closing_it_brings_them_back` |

## Limits

- Card pictures were seen as real images in kitty 0.51, also through tmux (2026-12-26); not yet with sixel, which takes longest: about 27 ms of work per picture.
- Image thumbnails on Windows and Linux terminals are not verified.
- `MYYOUTUBE_IMAGES=1` inside a tmux built with sixel (tmux 3.8 from Homebrew) picks sixel; in kitty, which has no sixel, the pictures then stay blank in every look.

## How to check it

`src/tests/unit/test_thumbnail_download.py`, `src/tests/unit/test_thumbnail_files.py`, `src/tests/unit/test_thumbnail_mode.py`, `src/tests/tui/test_thumbnail_teardown.py`, `src/tests/unit/test_card_art.py`, `src/tests/unit/test_card_pictures.py`, `src/tests/tui/test_card_pictures_live.py`.
