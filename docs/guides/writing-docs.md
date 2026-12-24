# Writing docs: mirrors, feature pages, drift

> Verified: 2026-12-24 · Sources: `.framework.json`, `.deslop.json`, `scripts/gate/run.sh`

The rules that apply when you change a source file's documents. The structure itself is in `AGENTS.md`; the map is [../README.md](../README.md).

## Which files have a mirror

Every file under `src/` except `src/tests/` and empty `__init__.py`, every file under `scripts/` except the vendored `scripts/gate/`, and
the launchers `termtube` and `termtube.cmd`. `src/player.py` is documented at `docs/code/src/player.py.md`.

## What a mirror contains

A mirror is not a restatement of the code. Write only what the code cannot say:

- why the file exists and what it owns (one paragraph);
- invariants, ordering constraints and threading rules a reader would break by accident;
- platform quirks and workarounds, each with the symptom that caused it;
- the non-obvious interface: who calls in, who is called, which worker group or message;
- known limits and sharp edges.

No function-by-function walk-through. If a function is clear from its name and body, it does not appear.

A source changed and its mirror still holds: `python3 scripts/gate/check-mirror-fresh.py --stamp <source> --why "<reason>"`, only after
reading both.

## Feature pages

Each page starts with `Verified` and `Sources`, `State` (built or partial), `Serves` (objectives of [../brief.md](../brief.md)) and `Owns`
(every source file belongs to a page). "Rules that must hold" is a table of rule and the test that proves it; `none yet` is counted in
`scripts/gate/baselines/untested-rules.json`, which only falls. When a page changes state, [../status.md](../status.md) changes with the index.

## Drift

A mirror that disagrees with its source, noticed while working on something else, is flagged to the user, not silently fixed, unless the fix
is trivial and your change depends on it.
