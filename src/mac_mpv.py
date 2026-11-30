"""Places the official macOS mpv.app in the managed bin dir. Stdlib only, like ``bootstrap``."""

from __future__ import annotations

import shutil
from pathlib import Path

_APP = "mpv.app"
_LAUNCHER = f'#!/bin/sh\nexec "$(dirname "$0")/{_APP}/Contents/MacOS/mpv" "$@"\n'


def install_app(unpacked: Path, bin_dir: Path) -> bool:
    """Copy the app found under ``unpacked`` into ``bin_dir`` and make ``bin_dir/mpv`` start it."""
    app = next((p for p in unpacked.rglob(_APP) if (p / "Contents" / "MacOS" / "mpv").is_file()), None)
    if app is None:
        print("    [!] mpv binary not found in .app bundle", flush=True)
        return False
    dest = bin_dir / _APP
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(app, dest, symlinks=True)
    (dest / "Contents" / "MacOS" / "mpv").chmod(0o755)
    # It forces a window and logs every play to ~/Library/Logs/mpv.log.
    (dest / "Contents" / "Resources" / "mpv.conf").unlink(missing_ok=True)
    shutil.rmtree(bin_dir / "lib", ignore_errors=True)  # left by installs that copied only the binary and its libraries
    launcher = bin_dir / "mpv"
    launcher.unlink(missing_ok=True)
    # A script, not a symlink: through a link mpv does not find its bundle and loses its native renderer.
    launcher.write_text(_LAUNCHER, encoding="utf-8", newline="\n")
    launcher.chmod(0o755)
    return True


def needs_reinstall(bin_dir: Path) -> bool:
    return not (bin_dir / _APP).is_dir()
