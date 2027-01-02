# src/tui/segment_skip.py

SponsorBlock auto-skip state for one track. `take(pos)` returns each segment once; the pointer only moves forward, so seeking back does not skip again. Replacing the object is how new segments or a new track reset it.

`POLL_INTERVAL_S` (1 s) is how often both players ask mpv for its position: each poll costs a thread and a wake-up. `early_poll_s` keeps skips on time at that interval: when the next segment starts sooner, it says when to poll once more. Not while paused (the position would not move and each extra poll would ask for another), never sooner than 0.1 s, and a little past the start so the extra poll lands inside the segment.

Reviewed: 6dd2f23c Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
