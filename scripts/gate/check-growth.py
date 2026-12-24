#!/usr/bin/env python3
"""A change that adds many net non-test source lines says why, and for which feature, in the growth log, in the same change.

    - YYYY-MM-DD +N (feature-page, other-page): why the lines are needed and what was considered for removal

The pages are names under the feature folder without `.md`. They are required while the `features` gate is on.
The new lines' numbers together cover the measured growth. Judged per change: growth split over commits under the limit
is not seen here, only in the review packet.
"""
import re
import sys

import config
import feature_pages
import lib
import worktree

ENTRY = re.compile(r"^- \d{4}-\d{2}-\d{2} \+(\d+)(?: \(([\w-]+(?:, [\w-]+)*)\))?: \S.*$", re.M)


def counted(repo, path):
    """Non-test source. A deleted file is judged by its name, so removals offset additions."""
    if config.is_test(path) or repo.outside(path):
        return False
    if (repo.root / path).is_file():
        return repo.language(path) is not None
    return config.suffix_language(path) is not None


def net_added(repo):
    return sum(delta for path, delta in worktree.line_deltas(repo.root).items() if counted(repo, path))


def entries(text):
    """{line: (lines it accounts for, feature names)}."""
    return {m.group(0): (int(m.group(1)), m.group(2).split(", ") if m.group(2) else []) for m in ENTRY.finditer(text)}


def new_entries(repo):
    """(lines accounted for, feature names) of each log line that HEAD does not have."""
    log = repo.cfg["growth_log"]
    if not (repo.root / log).is_file():
        return []
    old = entries(lib.head_text(repo.root, log) or "")
    return [found for line, found in entries(repo.read(log)).items() if line not in old]


def feature_problems(repo, logged):
    """While features are gated, growth names the feature it serves, and the name is a page."""
    if "features" not in repo.cfg["gates"]:
        return []
    log = repo.cfg["growth_log"]
    known = {page.name.removesuffix(".md") for page in feature_pages.load(repo)}
    named = {name for _, names in logged for name in names}
    problems = [f"{log}: `{name}` is not a feature page" for name in sorted(named - known)]
    if any(not names for _, names in logged):
        problems.append(f"{log}: a new line names no feature page: `- YYYY-MM-DD +N (feature-page): why`")
    return problems


def check(repo):
    added, limit = net_added(repo), repo.caps["growth_lines"]
    logged = new_entries(repo)
    problems = feature_problems(repo, logged)
    if added > limit and sum(count for count, _ in logged) < added:
        problems.append(f"+{added} net source lines (limit {limit}): add `- YYYY-MM-DD +{added} (feature-page): why` "
                        f"to {repo.cfg['growth_log']}")
    return lib.verdict(problems, f"growth ({added:+d} lines)")


def main(argv=None):
    args = lib.parser(__doc__).parse_args(argv)
    return lib.main_guard(lambda: check(config.open_repo(args)))


if __name__ == "__main__":
    sys.exit(main())
