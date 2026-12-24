"""Python complexity, branches and nesting by ruff, plus no def inside a def."""
import ast
import json
import re

import lib

DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)
SCOPES = DEFS + (ast.ClassDef,)
MEASURED = re.compile(r"\((\d+) > \d+\)")


def ruff_command(caps):
    return [
        lib.tool("ruff"), "check", "--isolated", "--no-cache", "--preview", "--ignore-noqa",
        "--output-format", "json", "--select", "C901,PLR0912,PLR1702",
        "--config", f"lint.mccabe.max-complexity={caps['py_complexity']}",
        "--config", f"lint.pylint.max-branches={caps['py_branches']}",
        "--config", f"lint.pylint.max-nested-blocks={caps['py_nesting']}",
    ]


def scopes(tree):
    """(first line, last line, dotted name) of every def, outermost first."""
    found = []
    pending = [(tree, "")]
    while pending:
        node, prefix = pending.pop()
        name = f"{prefix}{node.name}" if isinstance(node, SCOPES) else prefix.rstrip(".")
        if isinstance(node, DEFS):
            found.append((node.lineno, node.end_lineno, name))
        below = f"{name}." if name else ""
        pending.extend((child, below) for child in ast.iter_child_nodes(node))
    return sorted(found)


def symbol_at(spans, line):
    inside = [name for first, last, name in spans if first <= line <= last]
    return inside[-1] if inside else ""


def measured(message):
    found = MEASURED.search(message)
    return int(found.group(1)) if found else None


def ruff(repo, files):
    done = lib.run([*ruff_command(repo.caps), *files], repo.root, timeout=180, ok=(0, 1))
    spans = {}
    found = []
    for v in json.loads(done.stdout):
        path, line = lib.relative(repo.root, v["filename"]), v["location"]["row"]
        if path not in spans:
            spans[path] = scopes(parse(repo, path)) if v["code"] else []
        symbol = symbol_at(spans[path], line)
        found.append(lib.Violation(f"py:{v['code'] or 'syntax'}", path, line, v["message"], symbol, measured(v["message"])))
    return found


def nested_defs(tree):
    """Every def that has a def among its ancestors."""
    found = []
    pending = [(tree, False)]
    while pending:
        node, inside = pending.pop()
        if inside and isinstance(node, DEFS):
            found.append(node)
        below = inside or isinstance(node, DEFS)
        pending.extend((child, below) for child in ast.iter_child_nodes(node))
    return sorted(found, key=lambda node: node.lineno)


def parse(repo, path):
    try:
        return ast.parse(repo.read(path))
    except SyntaxError as error:
        raise lib.GateError(f"{path}:{error.lineno}: does not parse")


def nested(repo, path):
    tree = parse(repo, path)
    spans = scopes(tree)
    return [
        lib.Violation("py:nested-def", path, node.lineno, f"def {node.name} is inside a def", symbol_at(spans, node.lineno))
        for node in nested_defs(tree)
    ]


def violations(repo):
    files = repo.sources("python")
    if not files:
        return []
    return ruff(repo, files) + [item for path in files for item in nested(repo, path)]
