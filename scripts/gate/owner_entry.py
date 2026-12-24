"""Whether this change adds an owner's decision that names a path: the only way a baseline, a limit or a gate step loosens."""
import difflib
from pathlib import PurePath

import lib
import test_names

MARK = "Decided (owner)"
FIXED = ("scripts/verify.sh", ".deslop.json", ".framework.json")
LINT_NAMES = (
    ".swiftlint.yml", ".swiftlint.yaml", ".swift-format", "clippy.toml", ".clippy.toml", "rustfmt.toml", ".rustfmt.toml",
    "ruff.toml", ".ruff.toml", "setup.cfg", "tox.ini", ".flake8", ".pylintrc", "mypy.ini", "biome.json", ".shellcheckrc",
)
LINT_STEMS = ("eslint.config.", ".eslintrc")
CARGO_CONFIG = (".cargo/config.toml", ".cargo/config")


def guarded(repo, path):
    """What the gate measures with: its step list, its config, lint configs, the replaced-tests list, the owner's extra globs."""
    if path in FIXED or path in (test_names.replaced_path(repo), test_names.since_path(repo)):
        return True
    if repo.outside(path):
        return False
    name = PurePath(path).name
    if name in LINT_NAMES or name.startswith(LINT_STEMS) or path.endswith(CARGO_CONFIG):
        return True
    return any(lib.glob_pattern(glob).match(path) for glob in repo.cfg["guarded"])


def added(repo, base="HEAD"):
    """(line number, text) of every line of the owner's log that `base` does not have."""
    log = repo.cfg["owner_log"]
    if not (repo.root / log).is_file():
        return []
    now = repo.read(log).splitlines()
    was = (lib.head_text(repo.root, log, base) or "").splitlines()
    found = []
    for tag, _, _, first, last in difflib.SequenceMatcher(None, was, now, autojunk=False).get_opcodes():
        if tag in ("insert", "replace"):
            found += [(n, now[n]) for n in range(first, last)]
    return found


def entries(repo, base="HEAD"):
    """The added text of each `## ` entry that gained lines."""
    lines = added(repo, base)
    if not lines:
        return []
    starts = [n for n, line in enumerate(repo.read(repo.cfg["owner_log"]).splitlines()) if line.startswith("## ")]
    grouped = {}
    for number, text in lines:
        entry = max((start for start in starts if start <= number), default=-1)
        grouped[entry] = grouped.get(entry, "") + text + "\n"
    return list(grouped.values())


def names(repo, path):
    """The path counts only in backticks, so a longer path that contains it (its note, a copy) does not name it."""
    return any(MARK in text and f"`{path}`" in text for text in entries(repo))


def hint(repo, path):
    return f"  allowed only with an entry in {repo.cfg['owner_log']} that says \"{MARK}\" and names `{path}`"
