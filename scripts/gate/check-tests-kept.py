#!/usr/bin/env python3
"""No invariant test is lost since the commit named in <baseline_dir>/tests-kept-since: a missing one is listed with its replacement, or null.

Start it with `git rev-parse HEAD > <baseline_dir>/tests-kept-since`. The file is guarded like the gate's config, so
it cannot be removed or moved forward without the owner's entry; while it does not exist nothing is compared.
An invariant test is one whose name matches `invariant_pattern`. The list is <baseline_dir>/replaced-tests.json:
{"old_name": "new_name"}, or {"old_name": null} when the code the invariant guarded was deleted with it.
"""
import sys

import config
import lib
import test_names


def problem(repo, name, replaced, now):
    listed = test_names.replaced_path(repo)
    if name not in replaced:
        return f"{name}: an invariant test is gone since {test_names.since(repo)[:8]}; restore it, or name its replacement in {listed}"
    new = replaced[name]
    if new is None or (new in now and test_names.is_invariant(repo, new)):
        return None
    return f"{name}: its replacement `{new}` in {listed} is not an existing invariant test"


def check(repo):
    if not test_names.since(repo):
        return lib.verdict([], f"tests kept (no {test_names.since_path(repo)} yet)")
    replaced, now = test_names.replaced(repo), test_names.of(repo.root)
    gone = test_names.invariants(repo, test_names.removed(repo))
    found = [problem(repo, name, replaced, now) for name in gone]
    return lib.verdict([line for line in found if line], "tests kept")


def main(argv=None):
    args = lib.parser(__doc__).parse_args(argv)
    return lib.main_guard(lambda: check(config.open_repo(args)))


if __name__ == "__main__":
    sys.exit(main())
