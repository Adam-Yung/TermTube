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

## 2026-11-30 — TUI tests wait for states, not for fixed times

The pipeline failed again and again on one test or another, each passing on the developer's machine. Running every pause at a tenth of its length reproduced them all at once: 21 of 550 tests slept and then asserted. They now use `waits.until`, which has a 20 s limit and costs nothing when the state is already there; `src/tests/slow_machine.py` keeps the check repeatable. Pauses that give a thing the chance *not* to happen remain, since a longer wait cannot make them fail. Two failures first taken for slowness were app faults (a crash while a screen closed, the copy key blocking on `xclip`).

## 2026-12-24 — gates updated to the current framework; second de-slop

Decided (owner): "Update, allow baselines" for the copies in `scripts/gate/`. Baselines may record what stands today and only shrink.

- `scripts/gate/baselines/untested-rules.json` is new: the rules in feature pages that no test proves yet. Every other rule names its test.
- The structure, duplication and dead-code baselines were empty and are gone: no file means nothing is allowed.
- `.deslop.json` adds the `tests-kept` and `decisions` gates, names this file as the owner's log, and sets which test names count as
  invariants (never, refuse, cookie, incognito, redact, symlink, secret). `scripts/gate/baselines/tests-kept-since` holds the commit before this
  cleanup: such a test may move, not disappear.
- Not copied: `review-packet.py`, which needs files of the framework outside the gate folder.

The suite's network guard refused names but not a proxy: with `HTTPS_PROXY` set, tests asked it for `i.ytimg.com`. The guard now turns
proxies off too, in the tests and on the demo stage.

## 2026-12-24 — `actions/checkout` and `actions/setup-python` at v7

**Decided (owner):** move both to their newest major in the three workflows. The older majors ran on Node 20, which GitHub is retiring. The
other actions (Node setup and the Pages steps) were not part of the decision and stay as they are.
