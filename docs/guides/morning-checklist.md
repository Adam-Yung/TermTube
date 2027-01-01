# Live checks only a human can do

> Verified: 2027-01-01 04:25 · Sources: `src/tui/keymap.py`, `src/tui/screens/mixins/library_rail.py`, `src/config.py`, `src/tui/settings_fields.py`

The tests never touch YouTube, a real browser profile, or a real terminal. These checks cover what they cannot. Each item names the doc that records the assumption. Anything that fails: note the screen and the key, then see the doc.

## Needs a signed-in browser (agents cannot read your browser profile)

- [ ] **Home paging**: scroll past the first batch (80). Footer shows `loading 80 more…`, then the total. (`docs/decisions/feeds-and-paging.md`, `FeedCursor`)
- [ ] **History, YouTube side**: "YouTube history" in the History side list loads it, `I` imports it. Check the titles and channels look right. The real `:ythis` entry fields are unknown.
- [ ] **Resume**: play a video, quit, play it again. It resumes. (real mpv)
- [ ] **`q` queue** opens from each screen; `Ctrl+C` quits, also from the search field.
- [ ] **Incognito**: `Ctrl+N` (your terminal may keep it), then search and play. History and the search list are unchanged. (`docs/decisions/incognito.md`)
- [ ] **Linux hardware video** (`sudo apt install mpv`, then `termtube --update`): `termtube --debug`, scroll fast, press `a` right after reaching a row, then `v`. The log has one `resolve_stream_url` per video; the video log says `Using hardware decoding (nvdec)` or `(vaapi)`; no warning about the processor.
- [ ] **Local search**: `F6`, `/`, type part of a name that sits in a subfolder, `Enter`: the folder opens with the cursor on the file. Turn on Settings, Files & downloads, Show hidden files: a dot folder shows in the tab and in `/`. Start from `~` and check the prompt stays responsive while it indexes.
- [ ] **Shortcut folder**: after `termtube --update`, open the app or shortcut (Terminal.app and one other terminal). `F6` lists the home folder.
- [ ] **A live download**: `d` a video and an audio. Another player shows title and cover; `.jpg` and `.description` sit beside the file.
- [ ] **Terminal setting** (Settings, App): pick each installed terminal and a custom path, then open the desktop app or shortcut. Linux and Windows have never run it in a real desktop. (`docs/code/src/terminals.py.md`)
- [ ] **Cookie prewarm** (Settings, Account): on, then start the app. Home loads without a visible stall.
- [ ] **Errors in plain words**: with a signed-out browser, Home/Subscriptions say to sign in. Offline, the message says the network is down.
- [ ] **Thumbnails** show on Home (fixed 2026-11-18: the firewall's TLS inspection was rejecting `i.ytimg.com`; the app now trusts the macOS keychain).

Checked live on 2026-11-18 and removed from this list: search sort and type filters, channel Shorts/Live/Playlists and their continuations, a channel playlist opening (this found and fixed a parser bug).

## Needs a human eye

- [ ] **Layout at 80x24, 100x30 and wide**: Library with the left rail, the Actions panel (no entry repeated from the bottom bar, none cut off), the new-playlist box centered like other dialogs.
- [ ] **List pages fill the window**: resize the terminal and change its font size on Home and History. The list always ends at the page line, nothing scrolls, and the same video stays selected, without flicker. (`docs/decisions/feeds-and-paging.md`)
- [ ] **Pageless design** (Settings, Look: Classic): hold `j` on a long list, over a slow connection too. The list moves smoothly and the selected video stays put. (`docs/decisions/ui.md`)
- [ ] **Comments** (Modern, 130 columns or wider): rest on a few real videos, one with comments turned off; the frame fills or says why. (`docs/code/src/innertube_comments.py.md`)
- [ ] **Modern look** (Settings, Look) in a terminal with images (kitty or Ghostty, and one with sixel): pictures are sharp and in their cards. Hold `l` and `j` so the grid scrolls, open and close `?`, resize, quit: no picture stays behind, flickers or covers a dialog. (`docs/decisions/thumbnails.md`)
- [ ] **Scroll speed** (Modern): swipe the trackpad and turn a mouse wheel over the grid; try Slow, Normal and Fast (Settings, Look). The step counts are a first guess. (`docs/code/src/tui/wheel.py.md`)
- [ ] **Boxes beside the cards** (Modern, 130 columns or wider): `Tab` into Comments on a real video, scroll with `j`/`k` and with the trackpad, `Esc` back. (`docs/code/src/tui/widgets/info_box.py.md`)
- [ ] **Windows Terminal** looks right (CI covers behaviour only).
- [ ] **Delete in Library** asks first, then removes the file outright (no trash).
- [ ] **Playlists**: create, rename, add, remove, reorder; names with brackets or odd spaces.

## Decisions waiting for you

- No cross-process lock: two TermTube instances can overwrite each other's stores (`docs/decisions/concurrency.md`).
- Under 100 columns the channel page drops the info column.
- `Z` and `I` each work on one tab only.
- `home_revalidate` has no Settings row.
- Still cramped at 80x24 (Actions panel about 8 entries, list 40 wide).
- Your old watch history was lost when a test polluted `~/.config/TermTube/history.json`; restore from Time Machine if you have it (a backup of the config before the audit is at `~/.config/TermTube.backup-pre-audit-2026-11-17`).
