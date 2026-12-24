"""scripts/uninstall.sh in a throwaway home: what goes, and what stays unless --purge is given."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "uninstall.sh"
APP = (".local/share/TermTube/src/main.py", ".local/termtube-deps/bin/mpv")
CONFIG = ".config/TermTube/history.json"
CACHE = ".cache/termtube/feed.json"
DOWNLOAD = "Documents/TermTube/Video/clip.mp4"

pytestmark = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="needs bash")


@pytest.fixture
def home(tmp_path):
    root = tmp_path / "home dir"
    for name in (*APP, CONFIG, CACHE, DOWNLOAD):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
    return root


def uninstall(home, *flags):
    """Runs the script with the process tools and the shared /tmp folder out of its reach; returns the files left."""
    tools = home.parent / "bin"
    tools.mkdir()
    for name in ("pgrep", "pkill", "rmdir"):
        (tools / name).write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        (tools / name).chmod(0o755)
    env = {"PATH": f"{tools}:/usr/bin:/bin", "HOME": str(home), "TMPDIR": str(home.parent),
           "XDG_RUNTIME_DIR": str(home.parent)}
    subprocess.run(["bash", str(SCRIPT), "--force", *flags], check=True, capture_output=True, env=env)
    return {p.relative_to(home).as_posix() for p in home.rglob("*") if p.is_file()}


def test_uninstall_keeps_config_history_cache_and_downloads(home):
    assert uninstall(home) == {CONFIG, CACHE, DOWNLOAD}


def test_uninstall_purge_still_keeps_downloads(home):
    assert uninstall(home, "--purge") == {DOWNLOAD}
