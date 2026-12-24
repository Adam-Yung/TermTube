"""What the working tree changed against HEAD: staged, unstaged and untracked."""
import lib


def untracked(root):
    return [p for p in lib.git(root, "ls-files", "-z", "--others", "--exclude-standard").split("\0") if p]


def every_file(root):
    """Before the first commit everything is new."""
    return [p for p in lib.git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0") if p]


def changed(root):
    if not lib.has_head(root):
        return set(every_file(root))
    out = lib.git(root, "diff", "-z", "--name-only", "--no-renames", "HEAD")
    return {p for p in out.split("\0") if p} | set(untracked(root))


def whole(root, paths):
    return {p: len(lib.read(root, p).splitlines()) for p in paths if (root / p).is_file()}


def line_deltas(root):
    """Net lines added per file; a rename counts only its edits, an untracked file counts in full."""
    if not lib.has_head(root):
        return whole(root, every_file(root))
    deltas = {}
    records = iter(lib.git(root, "diff", "-z", "--numstat", "-M", "HEAD").split("\0"))
    for record in filter(None, records):
        added, removed, path = record.split("\t", 2)
        if not path:  # a rename: the old and new names follow as their own records
            next(records)
            path = next(records)
        if added != "-":
            deltas[path] = int(added) - int(removed)
    deltas.update(whole(root, untracked(root)))
    return deltas
