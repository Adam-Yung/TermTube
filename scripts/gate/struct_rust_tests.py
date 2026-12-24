"""A Rust source file names its tests (`mod tests;`), it does not hold them: a test body in the file hides how long the code is."""
import re

import lib

INLINE = re.compile(r"^[ \t]*#\[cfg\((?:test|all\(test\b[^\n]*)\)\][ \t]*\n?(?:[ \t]*#\[[^\n]*\n)*[ \t]*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*\{", re.M)
LOOSE = re.compile(r"^#\[(?:tokio::)?test\b[^\n]*\n(?:#\[[^\n]*\n)*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)", re.M)
RULE = "rust:inline-tests"


def in_file(path, text):
    found = []
    for match in INLINE.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        found.append(lib.Violation(RULE, path, line, f"mod {match.group(1)} has its body here; move it to a sibling file"))
    for match in LOOSE.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        found.append(lib.Violation(RULE, path, line, f"test {match.group(1)} is in a source file; move it to a tests file"))
    return found


def violations(repo):
    return [item for path in repo.sources("rust", tests=False) for item in in_file(path, repo.read(path))]
