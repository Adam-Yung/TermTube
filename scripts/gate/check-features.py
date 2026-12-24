#!/usr/bin/env python3
"""Every feature page names its state, the objectives it serves, the code it owns and the tests that prove its rules.

    check-features.py                  judges the feature pages against the objectives, the index and the tree
    check-features.py --update         lowers the count of rules that name no test (never raises it)
    check-features.py --list-unowned   prints the source files no page owns, and nothing else

The index (README.md of the feature folder) has one table row per page: the page in backticks, its state (built or
partial) in a cell of its own, and optionally the objective it is listed under. "Rules that must hold" is a table of
rule and named test; a rule with no test yet says `none yet` and is counted in untested-rules.json, which only falls.
"""
import re
import sys
from collections import Counter

import config
import feature_pages
import lib
import ratchet
import test_names

UNTESTED = "untested-rules.json"


def unowned(repo, pages):
    patterns = [lib.glob_pattern(glob) for page in pages for glob in page.owns]
    return [path for path in repo.product_files() if not any(p.match(path) for p in patterns)]


def serves_problems(page, objectives):
    if not page.serves:
        return [f"{page.path}: no `> Serves:` line in its first 15 lines"]
    return [f"{page.path}: Serves unknown objective `{i}`" for i in page.serves if i not in objectives]


def catch_all(repo, glob):
    """A glob whose fixed part is nothing, or only a top-level folder, claims everything there and tells nothing."""
    fixed = re.split(r"[*?]", glob)[0].strip("/")
    tops = {p.split("/")[0] for p in repo.product_files() if "/" in p}
    return not fixed or fixed in tops


def glob_problem(repo, page, glob):
    if catch_all(repo, glob):
        return f"{page.path}: Owns `{glob}` is a catch-all; name the folders or files of this feature"
    if not any(lib.glob_pattern(glob).match(path) for path in repo.files()):
        return f"{page.path}: Owns `{glob}` matches nothing"
    return None


def owns_problems(repo, page):
    if not page.owns:
        return [f"{page.path}: no `> Owns:` line in its first 15 lines"]
    return [p for p in (glob_problem(repo, page, glob) for glob in page.owns) if p]


def state_problems(page):
    return [] if page.state else [f"{page.path}: no `> State: built` or `> State: partial` line in its first 15 lines"]


def rule_problems(page, tests):
    """Problems of the rules table, and one violation per rule that names no test yet."""
    if page.rules is None:
        return [f'{page.path}: "Rules that must hold" must be a table: | Rule | Test |'], []
    problems, untested = [], []
    for rule, named in page.rules:
        problems += [f"{page.path}: the rule `{rule[:60]}` names `{name}`, which is not a test"
                     for name in named if name not in tests]
        if not named:
            untested.append(lib.Violation("untested-rule", page.path, 1, f"no test proves: {rule[:100]}"))
    return problems, untested


def row_problems(index, row, page):
    name, state, ids = row
    if page is None:
        return [f"{index}: lists {name}, which is not a page"]
    problems = []
    if page.state and state != page.state:
        problems.append(f"{index}: {name} says {state or 'no state'}, the page says {page.state}")
    problems += [f"{index}: {name} is under `{i}`, which its `> Serves:` does not name" for i in ids if i not in page.serves]
    return problems


def index_problems(repo, pages, objectives):
    index = f"{repo.cfg['feature_dir']}/README.md"
    if not (repo.root / index).is_file():
        return [f"{index}: missing"]
    rows = feature_pages.index_rows(repo.read(index), objectives)
    by_name = {page.name: page for page in pages}
    listed = Counter(name for name, _, _ in rows)
    problems = [f"{index}: does not list {name} in a table row" for name in by_name if not listed[name]]
    problems += [f"{index}: lists {name} {count} times" for name, count in listed.items() if count > 1]
    return problems + [line for row in rows for line in row_problems(index, row, by_name.get(row[0]))]


def page_problems(repo, pages, objectives):
    found = []
    for page in pages:
        found += state_problems(page) + serves_problems(page, objectives) + owns_problems(repo, page)
    return found


def check(repo, mode):
    objectives = feature_pages.objectives(repo)
    pages = feature_pages.load(repo)
    problems = page_problems(repo, pages, objectives) + index_problems(repo, pages, objectives)
    problems += [f"{path}: owned by no feature page" for path in unowned(repo, pages)]
    tests, untested = test_names.of(repo.root), []
    for page in pages:
        found, missing = rule_problems(page, tests)
        problems += found
        untested += missing
    counted = ratchet.apply("rules without a test", repo, {f"{repo.cfg['baseline_dir']}/{UNTESTED}": untested}, mode)
    return counted if mode == "report" else max(lib.verdict(problems, "features"), counted)


def list_unowned(repo):
    for path in unowned(repo, feature_pages.load(repo)):
        print(path)
    return 0


def main(argv=None):
    made = lib.parser(__doc__)
    made.add_argument("--list-unowned", action="store_true")
    ratchet.add_modes(made)
    args = made.parse_args(argv)
    if args.list_unowned:
        return lib.main_guard(lambda: list_unowned(config.open_repo(args)))
    return lib.main_guard(lambda: check(config.open_repo(args), args.mode))


if __name__ == "__main__":
    sys.exit(main())
