"""setup.sh installs the bundled tools from whatever folder it is started in."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "setup.sh"
PRINT_HELPERS = "header() { :; }; info() { :; }; error() { :; }; warn() { :; }; success() { :; }"


@pytest.mark.skipif(sys.platform == "win32", reason="a bash installer")
def test_the_bootstrap_runs_from_any_folder(tmp_path):
    app, elsewhere = tmp_path / "app dir", tmp_path / "else where*"
    for folder in (app / "src", app / ".venv/bin", elsewhere):
        folder.mkdir(parents=True)
    (app / "src/bootstrap.py").write_text("print('bootstrap ran')", encoding="utf-8")
    (app / ".venv/bin/python").symlink_to(sys.executable)
    function = SCRIPT.read_text(encoding="utf-8").split("\nbootstrap_deps() {")[1].split("\n}\n")[0]
    code = f"{PRINT_HELPERS}; bootstrap_deps() {{{function}\n}}\nbootstrap_deps"
    env = {"APP_DIR": str(app), "INTERACTIVE": "false", "PATH": "/usr/bin:/bin"}
    result = subprocess.run(["bash", "-c", code], cwd=elsewhere, env=env, capture_output=True, text=True)
    assert result.returncode == 0 and "bootstrap ran" in result.stdout, result.stderr
