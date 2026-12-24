#!/usr/bin/env python3
"""The gate's step list, its config, a lint config or the replaced-tests list changes only with the owner's decision in the same change.

The decision is an entry in the owner's log (`owner_log`) that says "Decided (owner)" and names the path in backticks.
An agent writes it only after the owner said yes, quoting them. Baselines are guarded by the ratchet itself.
"""
import sys

import config
import lib
import owner_entry
import worktree


def check(repo):
    if not lib.has_head(repo.root):
        return lib.verdict([], "gate changes")
    loosened = sorted(p for p in worktree.changed(repo.root) if owner_entry.guarded(repo, p) and not owner_entry.names(repo, p))
    problems = [line for path in loosened for line in (f"{path}: changed", owner_entry.hint(repo, path))]
    return lib.verdict(problems, "gate changes")


def main(argv=None):
    args = lib.parser(__doc__).parse_args(argv)
    return lib.main_guard(lambda: check(config.open_repo(args)))


if __name__ == "__main__":
    sys.exit(main())
