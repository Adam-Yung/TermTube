# UI decisions

## 2026-11-16 — Notifications styled like the dialogs, top right

Textual's default toast is a blue-grey slab with green, orange and magenta bars, the only part of the UI outside the black and red palette, and it sat bottom right on top of the Actions and Now Playing bar. Toasts now use the dialog background (`#141414`), the dialog border (`#333333`), and the list highlight's thick left bar: the theme accent for information, yellow for warning, and a full red border with pink text for errors. They are compact (`width: auto`, 24 to 50 cells, one row of padding less) and the rack docks top right under the tab bar. Rules live in `theme.tcss` (base block plus one `Toast.-information` line per theme). Rejected: custom toast widgets or an `App.notify` wrapper that adds icons; CSS alone was enough and messages keep their own glyphs.

## 2026-11-17 — Playlist `create` refuses an existing name

`playlist.create` used to reset a playlist of the same name to empty, so typing an existing name in the modal wiped it. It now returns `False` and writes nothing; the modal warns and adds nothing. The modal also pins the entry it holds (fat fields stripped) instead of relying on the video still being in the metadata cache, which is the stopgap for rows that showed a bare id; the full fix is the playlist v2 model (Phase 5).

## 2026-11-17 — List tools live in the shared list engine

Filter (`f`), marks (`m`/`M`), remove (`D`) and undo (`u`) are implemented once, in `VideoListPanel` plus `ListToolsMixin`, not per tab. A tab opts in to `D` by declaring a `Removal` in `MainScreen._removals()`; History is the first. Choices: the filter is substring-with-ranking over title and uploader/channel (own scorer, `src/fuzzy.py`, no dependency) and applies to every loaded page; the remove question is one inline line in the action bar where `y` confirms and any other key cancels without acting; undo keeps one removal for 30 s and covers entries only. History day headers are display-only rows inside the `ListView` (never in the page data), so paging and counts are unchanged; they are hidden while a filter is active. Keys `f m M D u` were free in every screen and modal; `J` `K` `Q` stay unbound until their phases.

## 2026-11-17 — Search stack: rows by id, breadcrumb shows depth

The Search tab keeps a stack of up to 20 searches (`src/search_stack.py`). A frame stores the page and the id of the highlighted row, not its index, so the restore survives re-paging. Backspace/Esc pops only when the tab-level `_nav_stack` (playlist back) is empty, so the other meanings are unchanged. The breadcrumb reads `‹ N searches · Backspace: back to “prev”` instead of the plan's `‹ 2 of 5 ›`: a pure stack has no forward half, so "n of m" would always read n of n.

## 2026-11-17 — Search suggestions on by default, opt-out

Typing in the search prompt asks `suggestqueries.google.com` (anonymous, no cookies, no account headers, verified TLS) for suggestions after a 250 ms pause, 2 or more characters. **Privacy:** the partial text reaches Google before the user submits anything, which no other part of the app does. The owner chose on-by-default (plan question E3) with an opt-out: `search_suggestions: false` or the Settings toggle, which carries a one-line note saying so. Mitigations: nothing but the text and a generic User-Agent is sent, one request per pause (an answer for older text is dropped), 2 s timeout, 16 KB cap, errors silent. Rejected: opt-in (nobody would find it), a local-only index (no new queries).

## 2026-11-17 — Search sort and type: InnerTube `params`, filters belong to the search frame

`s` and `t` on the Search tab pick sort and result type through the existing `SortModal` (now taking `options` and `title`; no second modal). The choice lives on the `SearchFrame`, so Backspace restores it with the results; a new query starts at relevance/all. The cache key is `query|sort|kind`. The request `params` blobs are protobuf: sort in field 1 (date 2, views 3), type in field 2.2 (video 1, channel 2, playlist 3). Single filters are the commonly documented values: `CAI=` date, `CAM=` views, `EgIQAQ==` video, `EgIQAg==` channel, `EgIQAw==` playlist; checked live on 2026-11-18: each type filter returns only that type, and view-count sort returns rows in descending views. Combined sort+type blobs (`CAISAhAB` ...) work too. Date sort changes the ranking toward recent uploads but is not strictly newest first (YouTube's own behaviour for the anonymous API; a quiet topic shows old videos first). Nothing was called offline; a wrong value would return unfiltered results, not an error. Playlist rows from search did not open in the app (Enter said "press b"); superseded 2026-11-22: they open the playlist page ([playlist-page.md](playlist-page.md)). Result cap 200 by continuations as the user pages; an extension re-reads the earlier pages and skips them rather than keeping a cursor, because the cursor would need to survive the search stack. yt-dlp cannot filter, so it is the fallback for relevance/all only.

## 2026-11-17 - Playlists v2 and management keys

Playlists are addressed by stable id (`pl_xxxx`), not name, so rename and the `playlist:<id>` tab id cannot break; names are unique case-insensitively. Items are history-style slim snapshots so a row never shows a bare id; v1 items migrate with an empty title that the cache fills on first open. v1 file backed up once as `playlists.json.v1`; duplicate names that differ by case become `Name (2)`. Keys: `n` new, `R` rename, `J`/`K` move, `P`/`S`/`E` play / shuffle / queue all (lower-case `p`, `s`, `e` were taken by the playlist dialog, search sort and row enqueue). Each is declared once in `keymap.PLAYLIST_TOOLS` and says what to open when used outside the Playlists tab, as `s`/`t` do on Search. Play-all replaces the audio queue; queue-all appends and skips tracks already queued. The playlist dialog selects with `Space` and applies with `Enter` (with nothing selected `Enter` still flips the highlighted row). Names are asked in a small `NameModal`, not inline in the bar: the action bar has no text input and the dialog reuses the playlist styling.

## 2026-11-17 - One Library tab with a left rail (P5.3, P5.4)

The Playlists tab is gone; F-keys are `F1` Home, `F2` Subscriptions, `F3` Search, `F4` History, `F5` Library, `F6` Help (the picker is 1-6). The Library tab has a
rail (All downloads, Videos, Audio, playlists, + New playlist). Focus: `Tab` toggles rail and list (no key changes meaning with state; `Tab` did nothing else
on this screen). In the rail `j`/`k`/`g`/`G` move, `Enter` shows the entry and focuses the list, `l`/`Right` returns to the list without choosing. `Esc` and
`Backspace` from the list go to the rail: nothing else used them on this tab once the playlist drill-down (`_open_playlist`, `_nav_stack`) was removed.
`D` on a rail entry deletes that playlist (the thing under the cursor), in the list it removes the row. Row actions are inert while the rail has focus.
`h`/`l` stay page keys: using `h` on page 1 to enter the rail would have given `h` a state-dependent meaning.

Narrow terminals (under 100 columns) collapse the rail into one docked line instead of overflowing; the same keys cycle its entries.

The filter hook is `VideoListPanel.set_matcher`; Library collections and playlists use `library_query.rank`, everything else keeps `fuzzy.rank`. Tokens
that do not parse stay free text so a typo never raises. A search across History, Library and playlists together stays out of scope.

## 2026-11-17 — History sources: `Y` switches, `I` imports

The History tab holds sources: Local (`history`), YouTube history (`history:yt`) and Watch Later (`history:wl`), the last two read-only from the account (P6.3 chose the History tab's source switch over a separate account-feeds picker: no new tab or modal). `Y` cycles them; `[` `]` are audio seek,
`Tab` belongs to the Library rail, and `Y` was free and reads as "YouTube". `I` imports the YouTube rows into the local history (a capital next to
nothing else, only active on that source). F4 returns to the last source used. `D` on a YouTube source only explains it cannot remove (the owner
made YouTube history read-only), and says to open youtube.com/feed/history instead, because `b` opens the selected video as everywhere. YouTube
rows carry no timestamps (the flat feed gives none that were verified): no day headers, a `YT` badge. Imported rows keep `watched_at=None` and sort
after dated ones (`docs/code/src/history.py.md`).

## 2026-11-17 — `playlist.transfer` removed

It had no UI and duplicated what the keys already do: `p` adds the selected video to other playlists and `D` removes it from the current one. A move is those two steps.

## 2026-11-18 — Layout rules: dialogs, the Enter menu, the Actions panel

The owner found modals off-center (the new-playlist prompt), a list-heavy dialog pushing its hint off the box, and shortcut entries cut off in the Actions panel and repeated from the footer. The rules, enforced by `src/tests/tui/test_layout_audit.py` (every modal at 80x24, 100x30, 120x40, 160x50 and 60x20):

- **One centering rule.** `ModalScreen { align: center middle; }` in `theme.tcss`; no per-modal `align`. Every dialog box has `class="dialog"` (sizes to its content, at most 90% of the screen high and wide, `min-width: 36`, scrolls itself when the screen is smaller than its content). Only width, background and border colour differ per dialog, set by id.
- **Lists scroll, not the frame.** A list in a dialog has `class="dialog-list"`: `height: auto; max-height: 50vh`. The title and hint stay in the box at any height; the list scrolls past half the screen. `1fr` or a fixed row cap cannot do this in an auto-height box (a fixed cap overflowed at 24 rows).
- **Minimum size.** Dialogs are meant for 80x24 and up. At 60x20 they stay on screen and centered, and the box scrolls its own content; nothing is drawn outside it.
- **The menu and the panel have one source.** `keymap.ROW_ACTIONS` lists the actions on the highlighted row; the Enter menu and the Actions panel both read it, and the key letter comes from the binding (`keymap.key_of`). The menu hides what would only answer with a hint for the row (missing file, live stream, already downloaded, the channel page's own channel).
- **The Actions panel never repeats the footer.** `/` search, `r` refresh, `,` settings, `?` help and `q` quit are footer keys and are not in the panel (a test compares them). The panel picks its column count from its width and grows to the rows it needs.
- `#thumbnail-area` is at most half the detail panel so the info and the panel fit on a 30-row terminal.


## 2026-11-18 — Main-screen layout rules (UI audit, part B)

The owner found part of the Library list pushed off screen next to the new rail. Cause: the rail was 26 cells and the list and detail panel were `45%` and `55%` of the whole row, so the three summed to more than the screen and the detail panel fell off the right edge (100x30, 120x40, 160x50). `src/tests/tui/test_screen_layout_audit.py` now opens every tab, every History source, every Library collection, the playlist view, the Following view and the channel page (Videos, Playlists, Shorts, Live, expanded description) at 80x24, 100x30, 120x40 and 160x50 with fake data.

- **Widths are fractions of what is left.** Rail `24`, list `9fr` (min 40), detail panel `11fr` (min 30). Under 100 columns the rail collapses to the one-line selector, so the list never drops below 40 cells at any size.
- **Breakpoints, not Python checks.** `App.HORIZONTAL_BREAKPOINTS` (`src/tui/layout.py`) puts `-narrow` / `-wide` on every screen; the stylesheet keys on it. Under 100 columns tabs use `padding: 0 1` (all six fit 80 columns; at `0 3` Library and Help were off screen) and the channel page hides its info column (22% of 80 columns left 17 cells; the list and detail panel get 55% / 45%). Judgment call for the owner: the channel info (subscribers, description) is not reachable under 100 columns.
- **Detail panel vertical budget.** Video info keeps 6 rows first (it showed 2 at 80x24). Then the Actions panel (at most 5 grid rows, ending in a `…` cell when entries do not fit). The thumbnail gets what is left, at most 25 rows and half the panel, and is hidden under 6 rows. At 80x24 with the one-line rail it is hidden.
- **Breadcrumbs are one line** with an ellipsis (the Following and YouTube-history breadcrumbs wrapped to two lines and were cut).
- **The one-line rail fits its width**: its `▸ i/n` position was 3 cells too wide and cut.

## 2026-11-18 — The Actions panel shows what applies (UI audit, part B)

The panel listed all 21 tools of every tab (7 rows at 100x30). The screen now answers `panel_hints()`: Enter plus the row actions that apply to the highlighted row (`ROW_ACTIONS` minus the Enter menu's hidden set; a playlist or channel row only gets copy URL and browser, and a channel row `⏎ Open channel`), then the tools that apply to the tab and focus (`keymap.PANEL_TOOLS`: `f` filter, `m` `D` where the tab can remove, `u` while an undo is open, `Y` and `I` on History, `Z` on Home, `F` on Subscriptions, `s` `t` on Search, `n` in Library, `R` `J K` `P` `S` `E` on a playlist; with the rail focused only the rail's tools; the channel page lists follow and, inside a playlist, play all, queue all and save). The `HAS_*` class flags are gone. The grid shows at most 5 rows and ends in `…` when entries do not fit; `?` lists every key.

## 2026-11-18 — Consistency pass (UI audit, part B)

- **Empty and failed lists speak in the list, not the breadcrumb.** `set_empty_message` and `set_error_message` showed their text in the one-line breadcrumb, which cut "No channels followed here yet. Press B on a channel page." at 80 columns and the multi-line "Feed loading failed" notice to its first line. They now use a wrapping `#list-message` that replaces the list until rows or the loading spinner come back. History and Library say what to do instead of "No items".
- **Notice wording.** A message that explains why a key did nothing (`_hint`, "Already playing this track.", "Already in the queue.", `Playlist "x" already exists.`) is a sentence with a period. A success notice is a fragment without one ("URL copied to clipboard", "Added to ..."). The terms are playlist (never "list") in labels: the panel says `New playlist` and `Save playlist`; removed (undoable) versus deleted (files gone, no undo).
- **Panel keys that exist.** `s` on local History opens the sort picker, so the panel lists it there. `HAS_*` flags were dead after the panel moved to `panel_hints`.
- **Key-consistency tests.** `test_help_matches_keymap.py`: every row action and panel tool key is in the help screen, the footer keys are, and F1..F6 match the tab count. `test_focus_after_modal.py`: Esc from each dialog returns focus to the list with the cursor kept.
- **Judgment calls left to the owner** (nothing was changed): the channel page hides its info column under 100 columns; Home, Subscriptions and Search answer `D` with a hint instead of hiding the key; `Esc` on the Library list moves to the rail (it never leaves the tab), while `Esc` on History, Home and Subscriptions does nothing; `Z` and `F` are single capital letters that only work on one tab each, like `Y` and `I`.

## 2026-11-18 — Wiring bug hunt: no hook defaults in mixins, tests read the MRO

- **A mixin does not ship a default for a hook another class provides.** `_removals`, `_after_removal` and `_crumbs` had empty defaults that only worked because the host or `LibraryRailMixin` sat earlier in the MRO. They are gone; the mixin docstrings say who provides them. The two defaults that stay (`_worker_start`, `_worker_end` in `DetailFocusMixin`, and `ChannelScreen._on_page_shown`) are listed with the reason in `test_mixin_wiring.py`.
- **Overrides are listed.** `test_mixin_wiring.py` holds, per screen, every name defined by more than one class in the MRO and the class that must win. A new duplicate fails until a person adds it with the winner.
- **Textual runs every class's `on_<message>` handler**, so two mixins handling the same message do not shadow each other (until one calls `prevent_default`). The only duplicate is `on_key`, listed.
- **`_pending_show` is reset by `_start_view`.** A waiting extension from the old view left it set; the new view's first background extension then jumped to its next page.
- **`theme.tcss` rules for `#list-loading` and `Scrollbar`** matched nothing (no such widget id, no such Textual type) and were removed; `test_theme_wiring.py` fails on a selector that names nothing composed.

## 2026-11-18 — List messages escape their text; debug logs are redacted
`VideoListPanel.set_error_message` / `set_empty_message` put text into markup. A raw exception text from yt-dlp (`[youtube] id: ...`, `[/x]`) raised `MarkupError` in the worker. They now escape (errors also cut at 400 characters). The `--debug` log passes every record through `logger.redact` so signed URLs and credentials never reach the file or the debug window.

## 2026-11-18 — `escape_markup` handles backslashes; every user text in a notice or log is escaped
A text ending in a backslash (or with one before `[`) escaped the closing tag that followed it: the tag showed as text and the style ran on (`[/y] \` in an error). Markup cannot spell a literal backslash there, so `escape_markup` puts a zero-width space after it. Notices and log lines that embed titles, playlist or channel names, URLs or error text (audio, download modal, playlist modal, channel follow, feed loader) now go through it too. `test_loader_errors.py` injects every typed error and a raw exception into each list loader.

## 2026-11-18 — `set_breadcrumb` takes plain text and escapes it
Search queries and playlist names went into the breadcrumb markup unescaped (`[/x]` in a query or a playlist name raised `MarkupError` on render). `VideoListPanel.set_breadcrumb` now escapes its argument; the channel screen no longer escapes first. `test_scale_edge.py` holds the 5000-row budget test (ranking 5000 rows is about 10 ms, so no cache of haystacks is needed), the odd-name playlist cases, garbage filter queries and hostile text in rows, notices, breadcrumbs and the detail panel.

## 2026-11-18 — History and Subscriptions use the Library's side list; `Y` and `F` are gone
The History tab had a `Y` key that cycled its sources, and Subscriptions had `F` for the Following list; Library had a rail. All three now share the rail: one entry per source (History: TermTube history, YouTube history, Watch Later; Subscriptions: Subscribed, Following), `Tab` moves focus between rail and list, `Enter` on an entry loads it. Each tab opens on its first entry. Rejected: keeping `Y` / `F` as aliases (two ways to do one thing, and the rail shows what sources exist). `Esc` / `Backspace` from the list now goes to the rail on all three tabs, so `Esc` no longer leaves Following (pick Subscribed). The widget and mixin keep their `Library` names; a rename is mechanical and not done yet.

## 2026-12-08 — `Ctrl+C` quits; `Ctrl+Q` no longer does
`Ctrl+C` is what people press to leave a terminal program, and Textual's default only showed a "press Ctrl+Q" hint; some editor terminals also swallow `Ctrl+Q`. `keymap.APP` binds `Ctrl+C` to quit with priority, and `TermTubeApp` sets `inherit_bindings=False` so Textual's own `Ctrl+Q` quit and `Ctrl+C` hint are gone: one quit key. Cost: `Ctrl+C` no longer copies in text fields (`Cmd+C` still does on macOS). Rejected: keeping `Ctrl+Q` as an alias (two keys for one thing, and the user asked for a replacement). Supersedes the `Ctrl+Q` part of the 2026-11-27 entry in `playback.md`.

## 2026-12-26 — Looks are panels behind one base, switched in place

The owner wants several list designs kept side by side: "Classic" (the paged list), a pageless variant of it, and a thumbnail grid called "Modern".
A look is a subclass of `VideoListPanel` plus one of `DetailPanel`; loaders, paging, marks and filter stay in the base and do not know which look is on.
A change applies when Settings closes, with the rows and the selected video kept, because looks can only be compared on the same videos.
`pageless` is its own setting and not a third look, as the owner asked: it is a version of Classic. Rejected: one panel that draws all looks (it would
branch everywhere), and applying a change at the next start.

## 2026-12-26 — Classic without pages: the list moves, the selected video does not

`pageless` turns Classic's pages into one list. The selected video keeps its place, two fifths down, and slides to the edges only at the ends:
the eye stays put, and there is no page edge to cross. Unselected rows have two lines and no gap, so 16 videos fit at 120x40 where a page holds 9.
Rejected: rows that shrink with distance (23 fit, but far rows lose their channel and every row changes shape while moving), shaded alternate rows
(not visible on this background), day headers on lines of their own (they would move the selected video), a list view that scrolls (it stops at
half rows, and 600 mounted rows are slow). `h`/`l` move one screenful so that nothing is skipped. Cost: denser rows than Classic's, and a click
leaves the cursor off its place until the next steps bring it back.

## 2026-12-26 — The Modern look: a page is a grid of cards that fills the window

The owner liked the thumbnail grid of the prototypes ("Wall") and named it "Modern" for users; the code says cards.
- **Pages, not scrolling**, as in Classic. The grid is chosen from the size of the window so that pictures are near 16:9, and leftover cells are spread over the cards. Rejected: a fixed card size, which leaves bands of empty space.
- **The information area is a quarter of the height** (4 to 13 rows) and has a fixed size. The owner asked for room for the description; a size that followed the text would move the cards with every cursor move.
- **`h` `j` `k` `l` move by card and turn the page at the edge**; `w`/`W` and `PgDn`/`PgUp` turn whole pages. The cursor comes in on the opposite side, in the same row or column, so the eye follows. Classic keeps its keys. Rejected: `h`/`l` as page keys here too, which leaves no key for the card beside.
- **The selection is a frame at the sides and a bright title.** A tint would spoil the picture, which is what one looks at.
- **The queue page stays a list.** Its order is its content and `J`/`K` move an item by one line; in a grid neither can be seen.
- **Days of the History are labels on cards.** A line per day would break the grid and leave holes.
- Pages that hold only channels, playlists or folders use low cards, because their pictures say little.

## 2026-12-26 — Modern is the default look

The owner asked for it, on condition that screenshots in a real terminal held up. They did, in kitty with real images at 80x24, 90x30, 120x40 and 180x50,
in all four themes and on every tab, the channel page, dialogs, Settings, filter, marks, remove and undo. A config that does not say `classic` now opens
Modern; an explicit `look: classic` stays. Classic and Pageless stay selectable. This changes what `h` `j` `k` `l` do for those who never chose a look.
Not seen: sixel. In tmux the cards are half-block art, readable by colour and shape only; real images there need the kitty protocol, and the image
library picks sixel in a tmux built with it, so that is left as it is.

## 2026-12-26 — What the default was checked with

Kitty screenshots of this day's build are in `~/Desktop/TermTube-modern-check-2026-12-26/` on the owner's Mac, outside the repository.
`scripts/e2e-local.py` passed its 14 steps on macOS with Modern as the default. Sixel was not seen. No release saved `look: classic` for
anyone: the setting is a day old, and the owner's config has no `look` line, so it opens Modern.

## 2026-12-27 — Wide windows put the details beside the cards, with comments; cards grow with the window

The owner found 7 by 5 cards too many and the area below hard to read, chose the framed side column from three mock-ups, and asked for
the spare height to hold comments. This supersedes "the information area is a quarter of the height" (2026-12-26) from 130 columns; under
it the area stays below, since a column beside it would leave the cards too narrow.
- **The wanted card width is a fifth of the window**, 30 to 48 cells, instead of a fixed 30. Rejected: a card count to aim at (a second
  rule for small windows) and a zoom setting (the owner asked for no hardcoded or manual choice).
- **Frames take their height from the window**, never from the text.
- **Comments cost two anonymous requests**, so they are asked only for a video the cursor rests on, kept in memory only, never retried,
  and dropped for the session after a 429. Rejected: yt-dlp (slow) and channel information (it repeats what the card says).

## 2026-12-27 — Comfortable cards are the default, and a setting

The owner asked for fewer, larger cards wherever the window has the room, with a choice in Settings. This supersedes the single card
width of the entry above: **Card size** is Comfortable (aim: a fifth of the window, 40 to 48 cells) or Compact (aim: 30, as Modern was
first built). Comfortable falls back to Compact when it would show fewer than six videos, so small windows are alike in both.
Rejected: a third, larger size (nobody asked) and a minimum window size as the switch (the grid itself says whether there is room).

## 2026-12-27 — The card size sets the number of videos in a row

The owner found Comfortable still too small on a maximised window (4 or 5 in a row) and asked for three in a row, four in the other size.
**Comfortable is 3 in a row, Compact 4**; a window too narrow for that shows fewer, and the height decides the rows.
This supersedes the wanted card width (the two entries above) and its rejection of a count, and the six-video fallback.

## 2026-12-28 — The Modern grid reads like text and scrolls by rows

The owner found `l` turning the page at the end of a row unnatural and asked for reading order (left to right, then down) with the selected
video roughly in the middle. This supersedes "pages, not scrolling" and "turn the page at the edge" of 2026-12-26 for Modern; Classic keeps both.
- **The grid moves by whole rows**, only when the selection would reach an outer row. With two rows there is no middle: the owner chose the
  top one, so that the next row is always in sight.
- **A click and `w`/`W` keep the place on screen**, so a double click hits the same card and a screenful skips nothing.
- **It is the window of the list without pages** (`SlidingList`). Rejected: a scrolling container (600 cards with pictures are slow, and it
  stops at half rows) and overlapping pages (the selection still jumps).
- Cost: a move of the grid redraws every picture on it, where a page turn did so once a screenful. Not seen in a sixel terminal.

## 2026-12-28 — The wheel moves a row, and its speed is a setting

The owner found the grid far too fast under a trackpad: each event turned a screenful. This supersedes the wheel of 2026-12-28 ("`w`/`W`
keep the place" still holds for the keys).
- **One row for every few events**, counted, with the first one after a pause acting at once. Rejected: rows by elapsed time (a swipe's
  length would not matter) and a row per event with Textual's sensitivity alone (it counts lines, not rows).
- **One setting, Slow / Normal / Fast**, since a terminal does not say whether a mouse or a trackpad sent the event.

## 2026-12-28 — Whole pictures; the end of the window cuts off a row

The owner did not want thumbnails cut and accepted fewer rows for it, saying a cut-off last row shows that the feed is endless. This
supersedes "the cards end at the edges and no row is cut off" (2026-12-26 and after) for Modern.
- **A picture's height follows from its width**, and rows of cards go on past the end. Rejected: whole rows with blank space below (a band
  of nothing) and pictures padded into stretched cards (bars beside every picture).
- **The selection and screenfuls count whole rows only.** The cut-off row is a preview: a click brings it in.
- **Half a row of rounding stretches the picture** instead of cropping it.
- **A sixel of a cut-off card is encoded for its visible rows**, as a terminal cannot clip one. Not seen in a sixel terminal.

## 2026-12-28 — The boxes about a video scroll, and Tab reaches them

The owner asked for Video, About and Comments to scroll, and chose `Tab` to get there.
- **Focus moves into the box** and `j`/`k` scroll it, as they move what one is looking at everywhere else. Rejected: two keys that
  scroll comments from the cards (About and Video would need a mouse) and the wheel alone.
- **The round is Comments, About, Video, side list, cards**, and leaves out boxes with nothing more: comments are what one comes for.
- **Comments are whole**, not three lines each: a box that scrolls has no reason to cut.
- The frames keep their size from the window.

## 2026-12-28 — More comments as you read

The owner asked for about 20 comments at first and more as the box is scrolled. One page of YouTube's is 20, so the first load is as
before and shows them all. The next page is asked for only near the end of a box the reader has scrolled: a cursor resting on a video
costs two requests, as it did. Rejected: reading ahead a second page (requests for text most never read).

## 2026-12-28 — What the boxes, pictures and comment pages were checked with

- **Kitty 0.51 on the demo stage**, 180x50 to 197x56 and 80x24: pictures 16:9 as block art and as kitty images, the last row cut off,
  `Tab` and `j` in Comments, the focused frame. This found three faults the tests had passed: `Tab` dead (focus allowed by a measure taken
  before the layout), the focused frame overridden by a more specific style, and block art squashed where a cell is not 1:2 (14 by 25
  here). The first of these has no test that failed with it: the pilot lays out before the paint does its measuring.
- **Comment pages, live**: three anonymous `/next` requests to `youtube.com`, seven seconds apart, on the canary's video. Two pages of 20
  threads, one token at the end of each list, the second page as `appendContinuationItemsAction`.
- **Not run:** sixel, and the wheel under a real trackpad.
