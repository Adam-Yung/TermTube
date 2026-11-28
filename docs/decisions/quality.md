# Quality gates

## 2026-11-28 — ratchets copied into the repo; one full de-slop

`scripts/gate/` holds copies of the de-slop ratchets and `docgate.py`, so the pipeline can run them without anyone's home folder. They
replace `check-doc-mirrors.sh` and `check-doc-links.py`. The pipeline runs them on Linux only: they judge text, not platform behaviour,
and the analyzers (`shellcheck`, `jscpd` pinned in `scripts/gate/lint/`) are there. Not judged: `scripts/*.ps1`, `termtube.cmd`
(no analyzer) and `scripts/gate/` itself. Counts may only shrink; at adoption every structure, duplication and dead-code count reached zero.

The test suite refuses to resolve names outside this machine: a test that reached YouTube hid a crash locally and showed it only in the
pipeline.

## 2026-11-28 — parallel tests; one page list; one rule for playing a local row

The suite took 11 to 12 minutes in one process; with `pytest-xdist` (owner approved the install) unit and TUI tests take about a minute on
the owner's Mac. Integration tests stay serial because a starting app stops every other TermTube mpv. That also showed the TUI tests had
been stopping the developer's own player on every run; `conftest.py` now blocks it.

`src/tui/pages.py` replaces three hand-kept page lists. For local files the guards stay at each network boundary, where a forgotten caller
still hits them; a single gateway would mean routing yt-dlp, InnerTube, SponsorBlock and thumbnails through one layer for no user gain.
Instead the two players share `playback_target`, `watch_url` raises for a local id, and one test lists every boundary.
