"""A Swift type is one piece: not spread over files by extensions, not over the type-lines limit, no closure parameter with a default."""
import re
from collections import defaultdict

import lib
import swift_decls

SIGNATURE = re.compile(r"\b(?:func\s+([^\s(<]+)|(init)[?!]?)\s*(?:<[^>(]*>)?\(")
ATTRIBUTE = re.compile(r"@\w+(\([^)]*\))?\s*")
COMMENT = re.compile(r"(?m)(^|\s)//[^\n]*")
ALIAS = re.compile(r"\btypealias\s+(\w+)[^=\n]*=[^\n]*->")
STORED = re.compile(r"(?m)^[ \t]+(?:(?:public|internal|fileprivate|private(?:\(set\))?|static|final|lazy|weak|nonisolated)\s+)*var\s+(\w+)\s*:\s*([^=\n{]+?)\s*=\s*\S")


def homes(declared):
    """{(target, type name): the file that declares it}."""
    return {(d.target, d.name): d.path for d in declared if d.kind != "extension"}


def fanout(declared):
    home = homes(declared)
    spread = defaultdict(set)
    for item in declared:
        where = home.get((item.target, item.name))
        if item.kind == "extension" and where and where != item.path:
            spread[where, item.name].add(item.path)
    return [
        lib.Violation("swift:type-fanout", path, 1, f"{name} is extended in {len(others)} other file(s): {', '.join(sorted(others))}", name, len(others))
        for (path, name), others in sorted(spread.items())
    ]


def sizes(declared, cap):
    home = homes(declared)
    total = defaultdict(int)
    for item in declared:
        where = home.get((item.target, item.name))
        if where:
            total[where, item.name] += item.lines
    return [
        lib.Violation("swift:type-lines", path, 1, f"{name} and its extensions are {count} lines, over {cap}", name, count)
        for (path, name), count in sorted(total.items()) if count > cap
    ]


def closing(text, start):
    """Index of the bracket that closes the one at `start`, string literals skipped; the end of the text when none does."""
    depth, at = 0, start
    while at < len(text):
        char = text[at]
        if char == '"':
            at = after_string(text, at)
            continue
        depth += (char in "([{") - (char in ")]}")
        if depth == 0:
            return at
        at += 1
    return len(text)


def after_string(text, start):
    at = start + 1
    while at < len(text) and text[at] != '"':
        at += 2 if text[at] == "\\" else 1
    return at + 1


def split(text, separator):
    """`text` cut at each `separator` that is outside every bracket."""
    parts, depth, last = [], 0, 0
    for at, char in enumerate(text):
        depth += (char in "([{") - (char in ")]}")
        if char == separator and depth == 0:
            parts.append(text[last:at])
            last = at + 1
    return parts + [text[last:]]


def is_closure(kind, aliases):
    """A function type: bare, attributed, optional, or a typealias of one. Not a collection or a generic that holds one, and not an
    `@autoclosure`, whose default is a value."""
    if "@autoclosure" in kind:
        return False
    kind = ATTRIBUTE.sub("", kind).strip()
    if kind.removesuffix("?") in aliases:
        return True
    if kind.endswith(")?"):
        kind = kind[1:-2].strip()
    return kind.startswith("(") and "->" in kind[closing(kind, 0) :]


def defaulted(parameters, aliases):
    """How many parameters are closures with a default value."""
    count = 0
    for parameter in split(parameters, ","):
        before_default = split(parameter, "=")
        kind = split(before_default[0], ":")
        if len(before_default) > 1 and len(kind) > 1 and is_closure(":".join(kind[1:]), aliases):
            count += 1
    return count


def owner(declared, path, line):
    inside = [d.name for d in declared if d.path == path and d.line <= line < d.line + d.lines]
    return f"{inside[0]}." if inside else ""


def default_closures(declared, path, text, aliases=frozenset()):
    """Comments are blanked first (the line numbers stay), so a commented-out signature is not a finding."""
    text = COMMENT.sub(lambda m: m.group(1), text)
    found = []
    for match in SIGNATURE.finditer(text):
        opened = match.end() - 1
        count = defaulted(text[opened + 1 : closing(text, opened)], aliases)
        if count:
            line = text.count("\n", 0, match.start()) + 1
            name = owner(declared, path, line) + (match.group(1) or match.group(2))
            found.append(lib.Violation("swift:default-closure", path, line, f"{name} has {count} closure parameter(s) with a default", name, count))
    return found + stored_closures(declared, path, text, aliases)


def stored_closures(declared, path, text, aliases):
    """A stored closure with a default is the same forgotten wire: a struct's memberwise init takes it as a default argument."""
    found = []
    for match in STORED.finditer(text):
        if is_closure(match.group(2), aliases):
            line = text.count("\n", 0, match.start(1)) + 1
            name = owner(declared, path, line) + match.group(1)
            found.append(lib.Violation("swift:default-closure", path, line, f"{name} is a stored closure with a default", name, 1))
    return found


def violations(repo):
    declared = swift_decls.load(repo)
    found = fanout(declared) + sizes(declared, repo.caps["swift_type_lines"])
    texts = {path: repo.read(path) for _, path in swift_decls.files(repo)}
    aliases = frozenset(name for text in texts.values() for name in ALIAS.findall(text))
    for path, text in texts.items():
        found += default_closures(declared, path, text, aliases)
    return found
