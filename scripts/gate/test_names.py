"""The names of the tests in a tree: the working tree, or a commit. A rewrite may move a test, not lose one."""
import json
import re
from collections import Counter

import lib

JS_CALL = ("-o", "-E", r"^[[:space:]]*(test|it)\(['\"`][^'\"`]+")
JS_NAME = re.compile(r"\(['\"`](.+)")
WORDS = r"^[[:space:]]*([@a-zA-Z()]+[[:space:]]+)*"
FINDERS = (
    ("*.swift", ("-o", "-E", WORDS + r"func test[A-Za-z0-9_]+"), re.compile(r"func (test\w+)")),
    ("*.swift", ("-o", "-E", r"^[[:space:]]*@Test.*func [A-Za-z0-9_]+"), re.compile(r"func (\w+)")),
    ("*.py", ("-o", "-E", WORDS + r"def test_[A-Za-z0-9_]+"), re.compile(r"def (test_\w+)")),
    ("*.go", ("-o", "-E", r"^func Test[A-Za-z0-9_]+"), re.compile(r"func (Test\w+)")),
    ("*.rs", ("-A3", "-E", r"^[[:space:]]*#\[(tokio::)?test"), re.compile(r"^[^/]*\bfn (\w+)")),
    ("*.mjs", JS_CALL, JS_NAME),
    ("*.js", JS_CALL, JS_NAME),
    ("*.ts", JS_CALL, JS_NAME),
)


def found(root, ref, glob, flags):
    where = [*flags, ref] if ref else ["--untracked", *flags]
    return lib.git(root, "grep", "-h", *where, "--", glob, ok=(0, 1)).splitlines()


def of(root, ref=None):
    """How many tests carry each name. A Rust test is the first `fn` within three lines of a `#[test]` attribute."""
    names = Counter()
    for glob, flags, name in FINDERS:
        names.update(name.search(line).group(1) for line in found(root, ref, glob, flags) if name.search(line))
    return names


def since_path(repo):
    return f"{repo.cfg['baseline_dir']}/tests-kept-since"


def since(repo):
    """The commit tests are compared with: the id in the guarded file. None while the file does not exist."""
    path = since_path(repo)
    if not (repo.root / path).is_file():
        return None
    commit = repo.read(path).strip()
    known = lib.run(["git", "cat-file", "-e", f"{commit}^{{commit}}"], repo.root, timeout=60, ok=(0, 1, 128))
    if not commit or known.returncode:
        raise lib.GateError(f"{path}: `{commit}` is not a commit of this repository")
    return commit


def removed(repo):
    """Names with fewer tests now than at the commit: Counter subtraction keeps a name when one of two same-named tests went."""
    return sorted(of(repo.root, since(repo)) - of(repo.root))


def replaced_path(repo):
    return f"{repo.cfg['baseline_dir']}/replaced-tests.json"


def replaced(repo):
    path = replaced_path(repo)
    return json.loads(repo.read(path)) if (repo.root / path).is_file() else {}


def is_invariant(repo, name):
    return bool(re.search(repo.cfg["invariant_pattern"], name, re.I))


def invariants(repo, names):
    return [name for name in names if is_invariant(repo, name)]
