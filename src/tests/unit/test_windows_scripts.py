"""termtube.cmd and setup.ps1, run for real on Windows with stand-ins for what they start."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="needs cmd and Windows PowerShell")


@pytest.mark.parametrize("code", [0, 3])
def test_uninstall_reports_whether_the_uninstaller_failed(tmp_path, code):
    """Also when the uninstaller has deleted termtube.cmd while cmd is still running it."""
    app = tmp_path / "app dir"
    (app / "scripts").mkdir(parents=True)
    launcher = app / "termtube.cmd"
    shutil.copy(ROOT / "termtube.cmd", launcher)
    script = f"Remove-Item -LiteralPath '{launcher}'; Write-Host 'uninstaller ran'; exit {code}"
    (app / "scripts" / "uninstall.ps1").write_text(script, encoding="utf-8")
    result = subprocess.run([str(launcher), "--uninstall"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert "uninstaller ran" in result.stdout and not launcher.exists()
    assert result.returncode == code and not result.stderr, result.stdout + result.stderr


def test_the_bootstrap_runs_from_any_folder(tmp_path):
    app, elsewhere = tmp_path / "app dir", tmp_path / "else where"
    for folder in (app / "src", elsewhere):
        folder.mkdir(parents=True)
    (app / "src" / "bootstrap.py").write_text("print('bootstrap ran')", encoding="utf-8")
    source = (ROOT / "scripts" / "setup.ps1").read_text(encoding="utf-8-sig")
    function = source.split("\nfunction Bootstrap-Dependencies {")[1].split("\n}\n")[0]
    levels = ("Info", "Success", "Warn", "Err")
    helpers = "".join(f"function Write-{level} {{ param($Msg) Write-Host $Msg }}\n" for level in levels)
    script = tmp_path / "run.ps1"
    script.write_text(
        f"{helpers}$AppDir = '{app}'\nfunction Join-Path {{ '{sys.executable}' }}\n"
        f"function Bootstrap-Dependencies {{{function}\n}}\nBootstrap-Dependencies\nWrite-Host \"back in $PWD\"\n",
        encoding="utf-8-sig",
    )
    command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]
    result = subprocess.run(command, cwd=elsewhere, capture_output=True, text=True, timeout=60)
    assert "bootstrap ran" in result.stdout, result.stdout + result.stderr
    assert "All dependencies installed." in result.stdout
    assert result.stdout.rstrip().endswith(elsewhere.name)
