"""Swift nesting, complexity and body length, by swiftlint with a config written from the caps."""
import json
import re
import tempfile
from pathlib import Path

import config
import lib


NAMED = (
    re.compile(r"\bfunc\s+([^\s(<]+)"),
    re.compile(r"\b(init|deinit|subscript)\b"),
    re.compile(r"\b(?:class|struct|enum|actor|extension|protocol)\s+([\w.]+)"),
)
MEASURED = re.compile(r"currently\D*(\d+)")


def declared(line):
    """A function before a type, so `class func name` is `name`; a comment names nothing."""
    code = line.split("//")[0]
    return next((found.group(1) for found in (pattern.search(code) for pattern in NAMED) if found), "")


def convert(repo, lines, found):
    """swiftlint names no declaration: the name is read from the line it points at, and is empty for a closure."""
    path, number = lib.relative(repo.root, found["file"]), found["line"] or 1
    if path not in lines:
        lines[path] = repo.read(path).splitlines()
    value = MEASURED.search(found["reason"])
    symbol = declared(lines[path][number - 1]) if number <= len(lines[path]) else ""
    return lib.Violation(f"swift:{found['rule_id']}", path, number, found["reason"], symbol,
                         int(value.group(1)) if value else None)


def swiftlint_config(caps):
    return "\n".join([
        "only_rules:", "  - nesting", "  - cyclomatic_complexity", "  - function_body_length",
        "  - closure_body_length", "  - function_parameter_count",
        "nesting:", "  type_level: 2", "  function_level: 0",
        "cyclomatic_complexity:", f"  warning: {caps['swift_complexity']}",
        "function_body_length:", f"  warning: {caps['swift_function_lines']}", "",
    ])


def violations(repo):
    files = [p for p in repo.sources("swift") if not config.is_test(p)]
    if not files:
        return []
    with tempfile.TemporaryDirectory(prefix="deslop-swiftlint.") as folder:
        settings = Path(folder, "swiftlint.yml")
        settings.write_text(swiftlint_config(repo.caps))
        cmd = [lib.tool("swiftlint"), "lint", "--config", str(settings), "--reporter", "json", "--quiet", "--no-cache"]
        done = lib.run(cmd + files, repo.root, timeout=600, ok=(0, 2))
    lines = {}
    return [convert(repo, lines, found) for found in json.loads(done.stdout)]
