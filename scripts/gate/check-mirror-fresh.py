#!/usr/bin/env python3
"""A changed source file comes with a changed mirror, or a mirror that says it was re-read.

    check-mirror-fresh.py                    judges every source changed against HEAD (staged, unstaged, untracked)
    check-mirror-fresh.py --stamp SOURCE... --why "REASON"
                                             after you re-read the mirror: writes `Reviewed: <hash8> REASON`, why it still holds

Which sources need a mirror: `mirrors` in .framework.json (the list docgate.py also reads), else every non-test source.
A source shorter than `mirrors.min_lines` is judged only when it has a mirror. That mirrors exist and have a source is
docgate.py's check, not this one.
"""
import fnmatch
import json
import re
import sys

import config
import lib
import worktree

REVIEWED = re.compile(r"^Reviewed: ([0-9a-f]{8})(?: (\S.*))?$", re.M)
SHORTEST_REASON = 20
FRAMEWORK = ".framework.json"


def mirror_of(repo, path):
    return f"{repo.cfg['mirror_dir']}/{path}.md"


def framework_mirrors(repo):
    path = repo.root / FRAMEWORK
    return (json.loads(path.read_text()).get("mirrors") or {}) if path.is_file() else {}


def matches(path, patterns):
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def judged(repo, path, spec):
    """A source that must have a mirror, or a shorter one whose optional mirror exists and so must stay true."""
    if len(repo.read(path).splitlines()) >= spec.get("min_lines", 0):
        return True
    return (repo.root / mirror_of(repo, path)).is_file()


def mirrored(repo, paths):
    spec = framework_mirrors(repo)
    present = [p for p in sorted(paths) if (repo.root / p).is_file()]
    if spec.get("sources"):
        listed = [p for p in present if matches(p, spec["sources"]) and not matches(p, spec.get("exclude", []))]
    else:
        sources = set(repo.sources(tests=False))
        listed = [p for p in present if p in sources]
    return [p for p in listed if judged(repo, p, spec)]


def hash8(repo, path):
    return lib.git(repo.root, "hash-object", "--", path).strip()[:8]


def reviewed(repo, source, mirror):
    """A stamp counts when it carries the source's hash and says why the mirror still holds."""
    stamps = REVIEWED.findall(repo.read(mirror))
    return any(stamp == hash8(repo, source) and len(why) >= SHORTEST_REASON for stamp, why in stamps)


def problem(repo, source, changed):
    mirror = mirror_of(repo, source)
    if not (repo.root / mirror).is_file():
        return f"{source}: no mirror {mirror}"
    if mirror in changed or reviewed(repo, source, mirror):
        return None
    return (f"{source}: changed but {mirror} is not; update it, or re-read it and run "
            f"check-mirror-fresh.py --stamp {source} --why \"why it still holds\"")


def check(repo):
    changed = worktree.changed(repo.root)
    found = [problem(repo, source, changed) for source in mirrored(repo, changed)]
    return lib.verdict([line for line in found if line], "mirror freshness")


def stamp(repo, source, why):
    mirror = repo.root / mirror_of(repo, source)
    if not (repo.root / source).is_file() or not mirror.is_file():
        raise lib.GateError(f"{source}: the source and its mirror {mirror_of(repo, source)} must both exist")
    text = REVIEWED.sub("", mirror.read_text()).rstrip("\n")
    mirror.write_text(f"{text}\n\nReviewed: {hash8(repo, source)} {why}\n")
    print(f"stamped {mirror_of(repo, source)}")


def stamp_all(repo, sources, why):
    if len(why.strip()) < SHORTEST_REASON:
        raise lib.GateError(f"--why needs a reason of at least {SHORTEST_REASON} characters: "
                            "what changed, and why the mirror still holds")
    for source in sources:
        stamp(repo, source, why.strip())
    return 0


def main(argv=None):
    made = lib.parser(__doc__)
    made.add_argument("--stamp", nargs="+", metavar="SOURCE")
    made.add_argument("--why", default="")
    args = made.parse_args(argv)
    if args.stamp:
        return lib.main_guard(lambda: stamp_all(config.open_repo(args), args.stamp, args.why))
    return lib.main_guard(lambda: check(config.open_repo(args)))


if __name__ == "__main__":
    sys.exit(main())
