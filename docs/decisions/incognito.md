# Incognito

What the `Ctrl+N` mode covers, and why.

## 2026-11-29 — Incognito is a runtime flag that stops recording, not anonymity

The owner wants to watch something without it entering history, on YouTube or in TermTube. Search and stream resolution already send no cookies,
so YouTube needed one change for every session (mpv no longer gets cookies, see [cookies-and-auth.md](cookies-and-auth.md)). Home and the other
account feeds stay: reading them records nothing.

- `Config.incognito`, outside the saved settings: off at every start, so it cannot be left on by accident. `Ctrl+N` toggles it.
  `Ctrl+I` is the same byte as `Tab` in a terminal, and `i` is Info.
- Not recorded: watch history, resume points, watch time, search history. No search suggestions. Resume points are still read.
- No disk traces of what was searched or watched: search and video caches, the played-video suppression list, SponsorBlock files, new
  thumbnails (throwaway directory) and the debug logs. Downloads and playlist edits are explicit and still save; downloading warns.
- A play that was incognito at any point stays unrecorded after the mode is turned off.
- Rejected: a module-global switch (hidden state in tests); making `JsonStore` read-only (it would block bookmarks and playlists too);
  folding the flag into the settings properties (the settings modal would save them as off).

- A search is private if it was submitted incognito, so leaving the mode before its results arrive writes nothing for it. Browsing those
  results afterwards, including the row selected when they arrive, is recorded like any browsing.
- No feed list is cached while incognito: without the entries on disk it could not be shown.
- The logger and thumbnail switches are module-level although a global switch was rejected above: both are process-wide sinks with no
  `Config` in reach. An autouse test fixture resets them.
