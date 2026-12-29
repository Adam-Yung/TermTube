# Configuration

> Verified: 2026-12-28 20:39 · Sources: `src/config.py`, `src/tui/settings_fields.py`, `src/tui/screens/settings_screen.py`
> State: built
> Serves: `ui`, `privacy`
> Owns: `src/config.py`, `src/tui/settings_fields.py`, `src/tui/screens/settings_screen.py`, `src/tui/screens/mixins/settings_actions.py`, `src/tui/widgets/settings_rows.py`

## What it does

One YAML file, created with defaults on first run. Nothing ships in the repo.

| | Path |
|---|---|
| macOS / Linux | `~/.config/TermTube/config.yaml` (`$XDG_CONFIG_HOME/TermTube/` if set) |
| Windows | `%APPDATA%\TermTube\config.yaml` |
| Elsewhere | `termtube --config FILE` |

History (`history.json`) and local playlists (`playlists.json`) sit next to it. Unknown keys in the file are preserved on save. Edit the file freely while the app is closed, or reload it from Settings.

## The Settings page

`,` opens a full page over any other page; `Esc` closes it and returns to exactly where you were. It edits nearly every key below.

- **Side menu**: Appearance, Playback, Files & downloads, History & search, Cache, Account, App. Moving in it (`j` `k`) shows the section at once. `l`, `Enter` or `Tab` goes into the settings, `h` or `Tab` back; `H` `L` change the section from either side. A `•` marks a section with something changed.
- **A setting** shows its name, its value and a line saying what it does. A value that is not the default names the default beside it; `Backspace` puts it back.
- `Enter` or `Space` switches, opens a picker, or opens a text field in the row. A refused value (unwritable directory, a name template with `..`, a number out of range) stays in the field with the reason under it.
- Every change is saved at once (there is no Save button); the row says so. A theme restyles every open page at once.
- Clearing the cache, the watch history or the search history is red and needs a second `Enter`; moving away cancels.
- `/` finds a setting by name, explanation or config key, across sections; `Esc` returns to the section.
- The file path is at the top right. App, "Reload from disk" re-reads the file after a hand edit (a parse error is reported and the settings in memory stay).

## Keys

| Key | Default | Meaning |
|---|---|---|
| `browser` | `auto` | cookie source for Home and Subscriptions: `auto`, `none`, or a browser name (`firefox`, `zen`, `chrome`, ...). See [accounts-and-cookies.md](accounts-and-cookies.md) |
| `video_dir` | `~/Documents/TermTube/Video` | where video downloads go; also scanned by the Library tab |
| `audio_dir` | `~/Documents/TermTube/Audio` | where audio downloads go; also scanned by the Library tab |
| `video_format` | `%(title)s_%(uploader)s.%(ext)s` | yt-dlp output template for videos, relative to `video_dir`. Subfolders are fine; an absolute path or a `..` part is refused with an error in the download dialog |
| `audio_format` | `%(title)s_%(uploader)s.%(ext)s` | yt-dlp output template for audio, relative to `audio_dir`, same rules |
| `preferred_quality` | `best` | default video download quality: `best`, `1080`, `720`, `480`, `360` |
| `theme` | `crimson` | `crimson`, `amber`, `ocean` or `midnight` (anything else falls back to `crimson`) |
| `terminal` | `auto` | terminal the desktop shortcut or macOS app opens: `auto` (the best installed one), a name Settings lists (`kitty`, `wezterm`, `gnome-terminal`, `wt`, …), or the full path of a terminal program. A path to a terminal TermTube does not know is run as `<path> -e <command>`; add `{cmd}` where it needs another form. One that cannot be started falls back to `auto`. Running `termtube` in a terminal ignores it |
| `thumbnail_format` | `auto` | `auto`: real image where the terminal supports it; `symbols`: always half-block art. Anything else reads as `auto` |
| `insecure_thumbnails` | `false` | `true` lets a thumbnail download retry without certificate verification after a TLS error (TLS-inspecting proxies). Only a literal `true` counts |
| `thumbnail_warning_dismissed` | `false` | set by the "no image support" dialog's "Never show again" |
| `sponsorblock.enabled` | `true` | fetch skip segments for playback |
| `sponsorblock.auto_skip` | `true` | seek past a segment automatically |
| `sponsorblock.categories` | `[sponsor, selfpromo]` | SponsorBlock categories to skip (a non-list reads as the default); values: sponsor, selfpromo, interaction, intro, outro, preview, filler, music_offtopic, poi_highlight |
| `cache_ttl.home` | `3600` | seconds a cached Home feed stays fresh |
| `cache_ttl.home_revalidate` | `600` | seconds after which a cached Home feed is shown at once and re-read in the background (no Settings row) |
| `cache_ttl.subscriptions` | `3600` | reserved for a subscription video feed (the Subscriptions tab lists channels, cached with the 1 h default); no Settings row until something reads it |
| `cache_ttl.yt_history` | `600` | seconds the YouTube history id list stays fresh |
| `cache_ttl.yt_watchlater` | `600` | seconds the Watch Later id list stays fresh |
| `cookie_prewarm` | `true` | read the browser cookies in the background after the first paint; only a literal `false` turns it off |
| `cache_ttl.search` | `1800` | seconds a cached search stays fresh |
| `cache_ttl.metadata` | `86400` | seconds cached video metadata stays valid |
| `history` | `true` | `false` records nothing in the local watch history (existing history stays until `--clear-history`); only a literal `false` turns it off |
| `search_history` | `true` | `false` stops recording searches and hides the history rows in the search prompt (existing queries stay until `--clear-history`); only a literal `false` turns it off |
| `search_suggestions` | `true` | `false` stops asking Google for search suggestions while you type (the partial text is sent to `suggestqueries.google.com`, anonymously); only a literal `false` turns it off. Settings has the toggle |
| `history_max` | `500` | most entries kept in the local history; clamped to 50..5000, a non-integer reads as 500 |
| `prefer_av1` | `false` | pick AV1 when YouTube offers it, for machines that decode it in hardware; off picks VP9 or H.264 at the same resolution and frame rate. Only a literal `true` turns it on. Settings has the toggle |
| `resume_playback` | `true` | start a video or track where it stopped last time (History rows show `▶ 2:05 / 10:00`); only a literal `false` turns it off. Needs history on. Settings has the toggle |
| `look` | `modern` | `modern` is a grid of thumbnails with the details below; `classic`, the only other value, is the list with the detail panel beside it. Settings has the choice (Look); it applies when Settings closes |
| `card_size` | `comfortable` | Modern: `comfortable` shows three videos in a row; `compact`, the only other value, four. A narrow window shows fewer. Settings has the choice (Card size) |
| `scroll_speed` | `normal` | how far the wheel and a trackpad move: `slow`, `normal` or `fast` (6, 3 or 1 events to a row of the grid or the list without pages; 1, 2 or 4 lines in a scrolling page). Settings has the choice (Scroll speed) |
| `pageless` | `false` | Classic as one continuous list instead of pages ([ui.md](ui.md)); a literal `true` only, and only the queue page shows it while `look` is `modern`. Settings has the toggle |
| `local_show_hidden` | `false` | the Local tab lists dot files and folders (and the Windows hidden attribute) when `true`; a literal `true` only. Applies at the next Local load |

There is no key for the length of a list page: it follows the window ([ui.md](ui.md)). A file that still has `rows_per_page` loads as before and
the key does nothing.

`cache_ttl` and `sponsorblock` merge one level deep: setting one sub-key keeps the other defaults.

## Rules

- A `cache_ttl` value that is not a whole number of 0 or more reads as that key's own default.
- Typed accessors validate (`theme`, `thumbnail_format`, `insecure_thumbnails`, `sponsorblock.categories`, `history`, `history_max`, `prefer_av1`, `resume_playback`); raw `config["x"]` / `config.get` do not.
- Code changes a setting with `config.set(key, value)` (dotted keys such as `cache_ttl.home` work) and persists it with `config.save()`, which returns False when nothing was written; `config.reload()` re-reads the file. Nothing outside `src/config.py` touches `_data`.
- Tests construct `Config(path=<tmp file>)`; the default path is the real user config.
- `termtube --clear-cache` removes cached feeds and metadata; it never touches config, history or playlists.
- `termtube --clear-history` erases the local watch history and the search history file contents at once and exits; nothing else changes.

Design record: `docs/decisions/config.md`; code: `docs/code/src/config.py.md`.

## Code

`src/config.py`, `src/tui/settings_fields.py` (the rows), `src/tui/screens/settings_screen.py` (the page), `src/tui/screens/mixins/settings_actions.py`,
`src/tui/widgets/settings_rows.py`.

## Limits

- `insecure_thumbnails`, `thumbnail_warning_dismissed` and the other cache times have no row. `cache_ttl.subscriptions` is read by nothing.

## How to check it

`src/tests/unit/test_config.py`, `src/tests/unit/test_settings_fields.py`, `src/tests/tui/test_settings.py` (values), `src/tests/tui/test_settings_page.py` (the page).
