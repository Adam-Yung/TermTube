# Local files

> Verified: 2027-01-01 04:30 · Sources: `src/local_files.py`, `src/local_media.py`, `src/path_match.py`, `src/tui/screens/local_search_modal.py`, `src/tui/screens/mixins/local_tab.py`
> State: built
> Serves: `library`, `playback`, `privacy`
> Owns: `src/local_files.py`, `src/local_media.py`, `src/path_match.py`, `src/tui/screens/local_search_modal.py`, `src/tui/screens/mixins/local_tab.py`

## What it does

The **Local** tab (`F6`) lists the folder TermTube was started in (the home folder if that folder is gone) like a list of videos.
`termtube DIR` lists `DIR` instead and opens on this tab without loading Home (`termtube .` opens the current folder's files; `~` and
relative paths work; a folder that is missing, not a folder or unreadable is refused with one line). `..` can still go above it.

The list holds:

- a `..` row (except at a drive or filesystem root), then the folders, then the audio and video files, each sorted by name; hidden
  entries are left out unless Settings → Files & downloads → `local_show_hidden` is on; folder rows show the thumbnail placeholder. `Enter` on a folder opens it, `Backspace` goes up and lands on the folder just left. The path is the breadcrumb.
- A file row's title is its file name. `ffprobe` reads the length of every file on the page in view (a resize that brings other files up included), in the background and one at a time. On
  the highlighted row it also shows streams (codec, size, frame rate, channels,
  sample rate), tags (title, artist, album, date, genre) and bit rate into the detail panel. The thumbnail is an image of the same name
  beside the file, else the embedded cover art, else a representative frame (chosen at reduced size) from 10% into the file (from 30% or 50% when that one is one flat colour).
- Files play as audio (`a`) or video (`v`), queue (`e`), resume and enter History like any row; `p` adds them to a local playlist
  (the record keeps the path, so they play from History and playlists too). `f` filters, `m` marks. On a folder row `a` `v` `e` play the
  media files directly inside it; the `..` row only opens the parent.
- `/` opens a fuzzy search over the folders and media files under the current folder and its subfolders, in the same prompt style as the
  YouTube search (no network, no suggestions, no history). Type letters of a name in order (`dsong` finds `Rock/deep song.mp3`); spaces
  split tokens that must all match. `Enter` on a folder opens it; on a file it opens the file's folder with the cursor on the file.
  Hidden entries follow `local_show_hidden`.
- `D` deletes the file, or the marked files, for good after one `y` / `N`. Folders are never deleted; a symlink row removes the link,
  not its target; a file that changed since the list was read is left alone.
- `d`, `c`, `y`, `b`, `V` and `A` answer that a local file has no YouTube page or quality choice; the Enter menu and the Actions panel
  leave them out. Items added to a Library playlist keep their video or audio badge, or show the file as missing.

## Privacy

Nothing about a local file leaves the machine: its id (`local-…`, a hash) is refused by stream resolution, InnerTube, SponsorBlock and
the thumbnail download, a local row without a path fails instead of reaching mpv's yt-dlp hook, and no YouTube URL can be built from the id. A new outbound call
that takes a video id joins the list in `src/tests/unit/test_local_never_online.py`. Tests:
`src/tests/unit/test_local_never_online.py`, `src/tests/unit/test_local_privacy.py`, `src/tests/tui/test_local_tab.py`.

## Rules that must hold

| Rule | Test |
|---|---|
| `ffmpeg` and `ffprobe` come only from the managed tools folder; without them rows have no details and no thumbnail. | `test_without_managed_tools_nothing_runs_even_if_path_has_them` |
| Lengths are read for the files on the page in view, one at a time, and reading stops when another page or folder is shown. | `test_every_file_on_the_page_gets_its_length_and_other_pages_wait`, `test_reading_lengths_stops_when_the_folder_changes` |
| A listing reads one folder and never recurses. | `test_folder_tracks_are_the_media_files_directly_inside`, `test_symlinked_folder_is_a_row_and_a_loop_cannot_hang_the_listing` |
| Only the `/` search walks subfolders: breadth-first, at most 20 000 entries and 8 levels, never entering a symlinked folder; the prompt says when a cap stopped it. | `test_walk_is_breadth_first_and_keeps_only_folders_and_media`, `test_walk_stops_at_the_entry_cap_and_says_so`, `test_walk_does_not_go_below_the_depth_cap`, `test_walk_lists_a_symlinked_folder_but_never_enters_it` |
| Paths reach mpv after `--` with `--access-references=no`: a file naming a URL inside is not followed. | `test_local_audio_does_not_follow_playlist_references_but_streams_are_unchanged`, `test_local_video_does_not_follow_playlist_references` |
| ffmpeg and ffprobe get paths as `file:` inputs. | `test_tools_get_the_path_as_a_file_url_after_their_options` |
| Titles and probe text drop control characters. | `test_hostile_names_keep_the_raw_path_but_show_a_clean_title`, `test_probe_text_drops_terminal_escapes_but_keeps_its_lines` |
| Names that do not encode as UTF-8 are not listed. | `test_a_path_that_cannot_be_encoded_is_neither_listed_nor_stored` |
| `.ts` is listed only when it is MPEG-TS. | `test_ts_is_video_only_when_it_is_mpeg_ts` |
| Playing a local file never touches the Home suppression list. | `test_local_ids_never_enter_the_home_suppression_list` |

## Limits

- A file whose length ffprobe cannot tell shows none, and is asked again when its page comes back.
- Playing a folder does not go into its subfolders. The `/` search lists folders and media only, and its index lives while the prompt is open (reopen it to see new files).
- Images in a real terminal were not looked at; the frame and cover paths are tested against the real managed ffmpeg.

## How to check it

`src/tests/unit/test_local_files.py`, `src/tests/unit/test_path_match.py`, `src/tests/tui/test_local_search.py`, `src/tests/unit/test_local_delete.py`, `src/tests/unit/test_local_media.py`,
`src/tests/integration/test_local_media_real.py`, `src/tests/tui/test_local_tab.py`. Wiring: [../code/src/tui/screens/mixins/local_tab.py.md](../code/src/tui/screens/mixins/local_tab.py.md),
decision: [../decisions/local-files.md](../decisions/local-files.md).
