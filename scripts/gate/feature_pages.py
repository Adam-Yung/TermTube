"""Reads the objectives table, the index rows, and each feature page's header lines and rules table."""
import re
from dataclasses import dataclass
from typing import Optional

import lib

HEAD_LINES = 15
SERVES = re.compile(r"^> Serves:(.+)$")
OWNS = re.compile(r"^> Owns:(.+)$")
STATE = re.compile(r"^> State: (built|partial)\s*$")
RULES = re.compile(r"^## Rules that must hold$(.*?)(?=^## |\Z)", re.M | re.S)
ROW = re.compile(r"^\|\s*`([\w-]+)`\s*\|")
PAGE_NAME = re.compile(r"`([\w-]+\.md)`")
STATE_CELL = re.compile(r"(built|partial)\b")
UNTESTED = "none yet"


@dataclass
class Page:
    path: str
    name: str
    serves: list
    owns: list
    state: str = ""
    rules: Optional[list] = None


def objectives(repo):
    source, heading = repo.cfg["objectives_file"], repo.cfg["objectives_heading"]
    if not (repo.root / source).is_file():
        raise lib.GateError(f"{source} is missing")
    section = re.search(rf"^## {re.escape(heading)}$(.*?)(?=^## |\Z)", repo.read(source), re.M | re.S)
    found = {m.group(1) for m in map(ROW.match, section.group(1).splitlines()) if m} if section else set()
    if not found:
        raise lib.GateError(f"{source} has no `## {heading}` table whose first column holds backticked ids")
    return found


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def rules(text):
    """[(rule, [test names])] of the table under "Rules that must hold"; None when the section is not a table of two columns."""
    section = RULES.search(text)
    if not section:
        return []
    lines = [line for line in section.group(1).splitlines() if line.strip()]
    rows = [cells(line) for line in lines if line.startswith("|")]
    if len(rows) < 3 or len(rows) != len(lines) or any(len(row) != 2 for row in rows):
        return None
    return [(rule, re.findall(r"`([^`]+)`", tests)) for rule, tests in rows[2:]]


def page(repo, path):
    text = repo.read(path)
    head = text.splitlines()[:HEAD_LINES]
    serves = [i for m in map(SERVES.match, head) if m for i in re.findall(r"[\w-]+", m.group(1))]
    owns = [g for m in map(OWNS.match, head) if m for g in re.findall(r"`([^`]+)`", m.group(1))]
    state = next((m.group(1) for m in map(STATE.match, head) if m), "")
    return Page(path, path.rsplit("/", 1)[-1], serves, owns, state, rules(text))


def index_rows(text, known):
    """(page name, state or "", objective ids) of every table row of the index that names a page."""
    rows = []
    for line in text.splitlines():
        named = PAGE_NAME.search(line) if line.startswith("|") else None
        if not named:
            continue
        states = [m.group(1) for m in map(STATE_CELL.match, cells(line)) if m]
        ids = [i for i in re.findall(r"`([\w-]+)`", line) if i in known]
        rows.append((named.group(1), states[0] if states else "", ids))
    return rows


def load(repo):
    folder = re.escape(repo.cfg["feature_dir"].rstrip("/"))
    paths = [p for p in repo.files() if re.fullmatch(rf"{folder}/[^/]+\.md", p) and not p.endswith("/README.md")]
    return [page(repo, p) for p in paths]
