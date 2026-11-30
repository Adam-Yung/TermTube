"""The Linux .desktop entry the installer writes."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "setup-shortcut.sh"


@pytest.mark.skipif(sys.platform == "win32", reason="a bash installer")
def test_the_desktop_entry_quotes_paths_and_asks_for_no_terminal(tmp_path):
    env = {"HOME": str(tmp_path), "BIN_DIR": "/b 100%", "APP_DIR": '/a $x"y', "PATH": "/usr/bin:/bin"}
    code = f'success() {{ :; }}; info() {{ :; }}; source "{SCRIPT}"; _install_linux_desktop'
    subprocess.run(["bash", "-c", code], env=env, check=True)
    entry = (tmp_path / ".local/share/applications/termtube.desktop").read_text(encoding="utf-8")
    assert "Terminal=false" in entry
    assert 'Exec="/a \\$x\\"y/.venv/bin/python3" "/a \\$x\\"y/src/terminals.py" "/b 100%%/termtube"' in entry
