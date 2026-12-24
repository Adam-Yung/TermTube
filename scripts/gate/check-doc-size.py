#!/usr/bin/env python3
"""What every session reads stays small (hard caps, no baseline), and the status keeps up with the feature index.

Caps: `doc_bytes` in .deslop.json (AGENTS.md, the status, the todo). Move history out; do not raise a cap.
Drift: the status file says "as of YYYY-MM-DD"; it changes with the feature index and is never dated before it.
"""
import re
import sys

import config
import lib
import worktree

DATE = re.compile(r"(?i)(?<=as of )\d{4}-\d{2}-\d{2}")


def sizes(repo):
    problems = []
    for path, cap in repo.cfg["doc_bytes"].items():
        full = repo.root / path
        size = full.stat().st_size if full.exists() else 0
        if size > cap:
            problems.append(f"{path}: {size} bytes, over the {cap} byte cap")
    return problems


def drift(repo):
    """A feature that changed state changes the index, and then the status."""
    status, index = repo.cfg["status_file"], f"{repo.cfg['feature_dir']}/README.md"
    if not (repo.root / status).is_file() or not (repo.root / index).is_file() or not lib.has_head(repo.root):
        return []
    changed = worktree.changed(repo.root)
    if index in changed and status not in changed:
        return [f"{status}: {index} changes and the status does not: update it with the same change"]
    stated = DATE.search(repo.read(status))
    indexed = lib.git(repo.root, "log", "-1", "--format=%cs", "--", index).strip()
    if indexed and (not stated or stated.group() < indexed):
        said = stated.group() if stated else "no `as of YYYY-MM-DD`"
        return [f"{status}: says {said}, and {index} last changed on {indexed}: bring the status up to date"]
    return []


def check(repo):
    return lib.verdict(sizes(repo) + drift(repo), "doc size")


def main(argv=None):
    args = lib.parser(__doc__).parse_args(argv)
    return lib.main_guard(lambda: check(config.open_repo(args)))


if __name__ == "__main__":
    sys.exit(main())
