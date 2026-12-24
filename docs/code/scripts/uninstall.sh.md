# scripts/uninstall.sh

Removes the app dir, the `~/.local/bin/termtube` symlink and `~/.local/termtube-deps`. With `--purge` also config, cache and logs. Reached through `termtube --uninstall` or directly. Windows counterpart: [uninstall.ps1](uninstall.ps1.md).

## Invariants

- Without `--purge`, `~/.config/TermTube` (config, history, cookies setting) and the cache survive; the summary says so.
- `remove_item` removes a symlink as a link (`rm -f`), never recursing into its target.
- Lists everything it will delete and asks `[y/N]` first; `--force` skips the prompt.

## Limits

- `--purge` removes the cache at `${XDG_CACHE_HOME:-~/.cache}/termtube` (lower case, as `plat.get_cache_dir` writes it; it said `TermTube`, which matched nothing on case-sensitive Linux).
- It stops running processes with `pkill -f "$APP_DIR/"`: only commands started from the installed app directory. A copy run from a git checkout is not stopped.
- It removes `termtube-mpv*.sock` from `$XDG_RUNTIME_DIR` or `/tmp/termtube-<uid>/` (the directory `plat._unix_ipc_dir` uses, [src/plat.py](../src/plat.py.md)) and removes that directory if empty.
- `src/tests/unit/test_uninstall.py` runs it in a throwaway home, with stubs for `pgrep`, `pkill` and `rmdir`.

Reviewed: 4ba6b490
