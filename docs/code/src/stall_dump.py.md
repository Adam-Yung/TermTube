# src/stall_dump.py

Evidence for a freeze nobody can reproduce. `faulthandler` runs its countdown in a C thread, so it fires even when the UI thread is blocked
or holds the interpreter lock. `TermTubeApp._watch_for_stalls` re-arms it from a UI timer once a second; a second without ticks is normal,
eight are a stall.

- Only with `--debug`: the file is `<log>-stall.log`, and stays empty in a healthy run. The log folder's pruning covers it.
- It holds stacks only (files, lines, function names), no values, so it needs no redaction.
- One countdown exists per process; nothing else may call `faulthandler.dump_traceback_later`.
- A Mac that sleeps for more than 8 s may leave one dump that is not a freeze.

Reviewed: b0e86124 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
