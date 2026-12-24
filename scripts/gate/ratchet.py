"""Per rule and symbol, how bad the code is against a committed baseline: a value may fall, never rise, never gain a key."""
import json
from collections import defaultdict

import lib
import owner_entry

SHOWN = 10


def key(item):
    return f"{item.path}::{item.symbol}" if item.symbol else item.path


def measure(violations):
    """{rule: {key: value}}: the measured values under a key added up; a hit that measures nothing counts as one."""
    cells = defaultdict(dict)
    for item in violations:
        row, name = cells[item.rule], key(item)
        row[name] = row.get(name, 0) + (1 if item.value is None else item.value)
    return {rule: dict(row) for rule, row in cells.items()}


def keys(first, second):
    for rule in sorted(set(first) | set(second)):
        for name in sorted(set(first.get(rule, {})) | set(second.get(rule, {}))):
            yield rule, name


def load(path):
    """No file means nothing is allowed: a clean repo needs no baseline."""
    return json.loads(path.read_text()) if path.exists() else {}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")


def save(path, cells):
    """An empty baseline is no file: a rule with nothing allowed needs no list."""
    clean = {rule: dict(sorted(row.items())) for rule, row in sorted(cells.items()) if row}
    if not clean:
        path.unlink(missing_ok=True)
        return
    write_json(path, clean)


def lowered(baseline, cells):
    out = defaultdict(dict)
    for rule, name in keys(baseline, cells):
        value = min(baseline.get(rule, {}).get(name, 0), cells.get(rule, {}).get(name, 0))
        if value:
            out[rule][name] = value
    return out


def compare(baseline, violations):
    """(rises, falls): report lines for values above the baseline, and for values below it."""
    cells = measure(violations)
    rises, falls = [], []
    for rule, name in keys(baseline, cells):
        was = baseline.get(rule, {}).get(name, 0)
        now = cells.get(rule, {}).get(name, 0)
        if now > was:
            rises.append(f"{rule}: {name}: {now} (baseline {was})")
            rises.extend(f"  {v.path}:{v.line}: {v.message}" for v in violations if (v.rule, key(v)) == (rule, name))
        if now < was:
            falls.append(f"{rule}: {name}: {now} (baseline {was}), run --update")
    return rises, falls


def raised(repo, rel, baseline, shape=dict):
    """Report lines for baseline cells above HEAD's, unless the owner's log names the baseline in this change."""
    if not lib.has_head(repo.root) or owner_entry.names(repo, rel):
        return []
    at_head = lib.head_text(repo.root, rel)
    head = shape(json.loads(at_head)) if at_head else {}
    found = []
    for rule, name in keys(baseline, {}):
        was, now = head.get(rule, {}).get(name, 0), baseline[rule][name]
        if now > was:
            found.append(f"{rel}: {rule}: {name}: {now} (HEAD has {was}): a baseline never goes up")
    if not found:
        return []
    more = [f"  and {len(found) - SHOWN} more in {rel}"] if len(found) > SHOWN else []
    return found[:SHOWN] + more + [owner_entry.hint(repo, rel)]


def totals(violations):
    cells = measure(violations)
    lines = [f"  {rule}: {len(row)} place(s), worst {max(row.values())}" for rule, row in sorted(cells.items())]
    return "\n".join(lines) or "  none"


def rule_sums(cells):
    return {rule: sum(row.values()) for rule, row in cells.items()}


def init(name, repo, parts):
    present = [rel for rel in parts if (repo.root / rel).exists()]
    if present:
        raise lib.GateError(f"{present[0]} exists: --init never overwrites a baseline")
    for rel, violations in parts.items():
        save(repo.root / rel, measure(violations))
    print(f"{name}: baseline written\n{totals(everything(parts))}")
    return 0


def everything(parts):
    return [item for violations in parts.values() for item in violations]


def rebuild(name, repo, parts):
    """After files moved or split: new keys, only if no rule's total grew. The new keys still need the owner's entry."""
    was = defaultdict(int)
    for rel in parts:
        for rule, total in rule_sums(load(repo.root / rel)).items():
            was[rule] += total
    now = rule_sums(measure(everything(parts)))
    grown = [f"{rule}: total {total} (baseline {was[rule]})" for rule, total in sorted(now.items()) if total > was[rule]]
    if grown:
        return lib.verdict(grown, f"{name} (baseline not rebuilt)")
    owed = []
    for rel, violations in parts.items():
        save(repo.root / rel, measure(violations))
        owed += raised(repo, rel, load(repo.root / rel))
    return lib.verdict(owed, f"{name} (baseline rebuilt)")


def judge(name, repo, parts, mode):
    rises, falls = [], []
    for rel, violations in parts.items():
        path = repo.root / rel
        baseline = load(path)
        more, less = compare(baseline, violations)
        if mode == "update":
            baseline = lowered(baseline, measure(violations))
            save(path, baseline)
            less = []
        rises += more + raised(repo, rel, baseline)
        falls += less
    return lib.verdict(rises + falls, f"{name} (baseline lowered)" if mode == "update" else name)


def apply(name, repo, parts, mode):
    """parts is {baseline path: its violations}; mode is None (check), "init", "update", "rebuild" or "report"."""
    if mode == "report":
        print(f"{name}:\n{totals(everything(parts))}")
        return 0
    if mode == "init":
        return init(name, repo, parts)
    if mode == "rebuild":
        return rebuild(name, repo, parts)
    return judge(name, repo, parts, mode)


def add_modes(made):
    group = made.add_mutually_exclusive_group()
    group.add_argument("--init", dest="mode", action="store_const", const="init", help="create the baseline")
    group.add_argument("--update", dest="mode", action="store_const", const="update", help="lower the baseline")
    group.add_argument("--rebuild", dest="mode", action="store_const", const="rebuild",
                       help="after moves or splits; refused if a rule's total grew")
    group.add_argument("--report", dest="mode", action="store_const", const="report", help="print the values only")
