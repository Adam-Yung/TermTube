# src/mac_mpv.py

Puts the official macOS `mpv.app` into the managed bin dir for `src/bootstrap.py`, which downloads and unpacks it. Stdlib only, for the same reason as `bootstrap`. Decision: [docs/decisions/runtime-and-env.md](../../decisions/runtime-and-env.md).

## The whole bundle

mpv's native renderer needs `Contents/Frameworks/libMoltenVK.dylib` and `Contents/Resources/vulkan/icd.d/`. Without them it falls back to `cocoa-cb`, where video sometimes plays with no window.

## Invariants

- `bin/mpv` stays the one path callers use (`player.mpv_exe`, the dependency check). It is a script that `exec`s the binary, so the process id, signals, exit codes and command line stay mpv's own.
- Not a symlink: mpv then does not find its bundle.
- `Contents/Resources/mpv.conf` is deleted. It sets `pseudo-gui` and writes `~/Library/Logs/mpv.log` for every play.
- `bin/lib/` from the earlier layout is removed.
- `needs_reinstall` is true without `bin/mpv.app`, which moves existing installs to this layout.

Reviewed: feba59b9
