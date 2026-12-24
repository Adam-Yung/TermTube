#!/usr/bin/env python3
"""A long decision log starts with "Current rules": the rules in force, each with its entry's date, digested through a date.

A log is append-only, so it only grows; past `decision_digest_bytes` nobody reads it whole. The digest is a reading of
the log: where it and an entry disagree, the entry holds and the digest is corrected.
"""
import re
import sys

import config
import lib

SECTION = re.compile(r"^## (.+)$", re.M)
THROUGH = re.compile(r"digest through (\d{4}-\d{2}-\d{2})", re.I)
ENTRY = re.compile(r"^## (\d{4}-\d{2}-\d{2})", re.M)
DATED = re.compile(r"\(\d{4}-\d{2}-\d{2}\)\s*$")


def digest(text):
    """The text of the "Current rules" section when it is the first section, else None."""
    sections = list(SECTION.finditer(text))
    if not sections or sections[0].group(1).strip() != "Current rules":
        return None
    end = sections[1].start() if len(sections) > 1 else len(text)
    return text[sections[0].end() : end]


def bullets(section):
    """Each `- ` bullet as one line, its continuation lines joined."""
    return [" ".join(part.split()) for part in re.split(r"^- ", section, flags=re.M)[1:]]


def problems(path, text):
    rules = digest(text)
    if rules is None:
        return [f'{path}: over the size limit, so its first section must be "## Current rules" '
                "(the rules in force, each ending with its entry's date in brackets)"]
    through = THROUGH.search(rules)
    if not through:
        return [f"{path}: Current rules needs a line `Digest through YYYY-MM-DD.`"]
    found = [f"{path}: the rule `{line[:60]}` does not end with its entry's date in brackets"
             for line in bullets(rules) if not DATED.search(line)]
    newer = sorted({date for date in ENTRY.findall(text) if date > through.group(1)})
    if newer:
        found.append(f"{path}: entries of {', '.join(newer)} are newer than the digest ({through.group(1)}): "
                     "bring Current rules up to date")
    return found


def check(repo):
    folder, limit = repo.cfg["decisions_dir"].rstrip("/") + "/", repo.caps["decision_digest_bytes"]
    found = []
    for path in repo.files():
        if path.startswith(folder) and path.endswith(".md") and (repo.root / path).stat().st_size > limit:
            found += problems(path, repo.read(path))
    return lib.verdict(found, "decision digests")


def main(argv=None):
    args = lib.parser(__doc__).parse_args(argv)
    return lib.main_guard(lambda: check(config.open_repo(args)))


if __name__ == "__main__":
    sys.exit(main())
