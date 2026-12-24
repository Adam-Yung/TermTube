#!/usr/bin/env python3
"""Structure ratchet: the nesting, complexity and length of each function and file may only go down.

    check-structure.py            fails when a value rose, a new one appeared, or one fell below its baseline
    check-structure.py --update   lowers the baselines (never raises them)
    check-structure.py --rebuild  after files moved or split; refused if a rule's total grew
    check-structure.py --init     creates the baselines of a repo that has violations; refuses to overwrite one
    check-structure.py --report   prints the values (the baseline measurement)

One baseline per language (structure-<language>.json), so two worktrees that fix different languages do not edit the
same file. No file means nothing is allowed.
"""
import fnmatch
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import config
import lib
import ratchet
import struct_js
import struct_limits
import struct_python
import struct_rust
import struct_rust_tests
import struct_shell
import struct_swift
import struct_swift_types

RULES = (struct_swift, struct_swift_types, struct_python, struct_js, struct_rust, struct_rust_tests, struct_shell,
         struct_limits)


def refuse_unanalyzed(repo):
    """A language with no analyzer here is a hole in the gate until the owner accepts it by name."""
    present = Counter(repo.language(p) for p in repo.sources())
    holes = [f"{lang} ({count} files)" for lang, count in sorted(present.items())
             if lang not in config.ANALYZED and lang not in repo.cfg["unanalyzed_ok"]]
    if holes:
        raise lib.GateError(f"no complexity analyzer for {', '.join(holes)}: add the language to unanalyzed_ok "
                            "in .deslop.json (owner's call) and lint it another way")


def baseline(repo, language):
    return f"{repo.cfg['baseline_dir']}/structure-{language}.json"


def by_language(repo, found):
    """Every baseline that exists gets a part, so a file whose violations are all gone still asks for --update."""
    folder = repo.root / repo.cfg["baseline_dir"]
    parts = {f"{repo.cfg['baseline_dir']}/{path.name}": [] for path in sorted(folder.glob("structure-*.json"))}
    for item in found:
        parts.setdefault(baseline(repo, repo.language(item.path) or "other"), []).append(item)
    return parts


def skipped(repo, rule):
    return any(fnmatch.fnmatch(rule, pattern) for pattern in repo.cfg["skip_rules"])


def check(args):
    repo = config.open_repo(args)
    refuse_unanalyzed(repo)
    with ThreadPoolExecutor(len(RULES)) as pool:
        results = list(pool.map(lambda rule: rule.violations(repo), RULES))
    found = sorted((v for result in results for v in result if not skipped(repo, v.rule)),
                   key=lambda v: (v.path, v.line, v.rule))
    return ratchet.apply("structure", repo, by_language(repo, found), args.mode)


def main(argv=None):
    made = lib.parser(__doc__)
    ratchet.add_modes(made)
    args = made.parse_args(argv)
    return lib.main_guard(lambda: check(args))


if __name__ == "__main__":
    sys.exit(main())
