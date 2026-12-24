"""Top-level Swift declarations read from text: a formatter puts them, and their closing brace, at column 0."""
import re
from dataclasses import dataclass

TARGET = re.compile(r"^((?:.*/)?Sources/[^/]+)/")
MODIFIERS = r"(?:(?:@\w+(?:\([^)]*\))?|public|package|internal|private|fileprivate|final|open|indirect|nonisolated)\s+)*"
DECLARED = re.compile(rf"^{MODIFIERS}(class|struct|enum|actor|protocol|extension)\s+(\w+)")


@dataclass(frozen=True)
class Declaration:
    target: str
    path: str
    kind: str
    name: str
    line: int
    lines: int


def length(lines, start):
    """Lines from a declaration to its closing brace; one when it opens and closes on its own line."""
    if "{" in lines[start] and lines[start].count("{") == lines[start].count("}"):
        return 1
    for number in range(start + 1, len(lines)):
        if lines[number].startswith("}"):
            return number - start + 1
    return len(lines) - start


def in_file(target, path, text):
    lines = text.splitlines()
    found = []
    for number, line in enumerate(lines):
        declared = DECLARED.match(line)
        if declared:
            found.append(Declaration(target, path, declared.group(1), declared.group(2), number + 1, length(lines, number)))
    return found


def target_of(path):
    """The SwiftPM target folder (`.../Sources/<Target>`); outside a package, the file's top folder."""
    found = TARGET.match(path)
    return found.group(1) if found else path.split("/")[0]


def files(repo):
    """(target, path) of every Swift source file that is not a test."""
    return [(target_of(p), p) for p in repo.sources("swift", tests=False)]


def load(repo):
    return [item for target, path in files(repo) for item in in_file(target, path, repo.read(path))]
