"""``termtube --doctor``: what it reports, its exit code, and that a broken setup cannot crash it."""

import subprocess
import sys

import pytest

from src import main, plat

TOOLS = ("deno", "mpv", "ffmpeg")


def _fake_version(cmd, **_kwargs):
    return subprocess.CompletedProcess(cmd, 0, stdout=f"{plat.Path(cmd[0]).stem} 9.9\nbuilt by x\n")


def _cannot_run(cmd, **_kwargs):
    raise OSError("bad executable")


@pytest.fixture
def managed_bin(monkeypatch, tmp_path):
    """An empty managed bin dir; whatever is put in it reports version ``<name> 9.9``."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    monkeypatch.setattr(plat, "get_deps_bin", lambda: bin_dir)

    monkeypatch.setattr(subprocess, "run", _fake_version)
    return bin_dir


def _install(*names):
    for name in names:
        plat.tool_path(name).touch()


def _doctor(monkeypatch, capsys, config):
    monkeypatch.setattr(sys, "argv", ["termtube", "--doctor", "--config", str(config)])
    monkeypatch.setattr("src.deps.check_dependencies", lambda: pytest.fail("--doctor must not offer an install"))
    with pytest.raises(SystemExit) as exit_info:
        main.main()
    return exit_info.value.code, capsys.readouterr().out


def test_healthy_install_is_reported_and_exits_zero(managed_bin, monkeypatch, capsys, tmp_path):
    _install(*TOOLS)
    config = tmp_path / "config.yaml"
    config.write_text("browser: auto\nterminal: kitty\n", encoding="utf-8")
    monkeypatch.setattr("src.browsers.detect_installed_browsers", lambda: [{"name": "zen", "label": "Zen"}])

    code, out = _doctor(monkeypatch, capsys, config)

    assert code == 0
    for name in TOOLS:
        assert f"{name} 9.9" in out and str(plat.tool_path(name)) in out
    assert all(part in out for part in (main._VERSION, sys.version.split()[0], "yt-dlp", str(config), "zen", "kitty"))
    assert "built by" not in out


def test_missing_managed_tool_exits_one_and_writes_no_config(managed_bin, monkeypatch, capsys, tmp_path):
    _install("deno", "ffmpeg")
    config = tmp_path / "config.yaml"
    monkeypatch.setattr("src.browsers.detect_installed_browsers", lambda: [])

    code, out = _doctor(monkeypatch, capsys, config)

    assert code == 1
    assert "not installed" in out
    assert not config.exists()


def test_tool_that_does_not_run_exits_one(managed_bin, monkeypatch, capsys, tmp_path):
    _install(*TOOLS)

    monkeypatch.setattr(subprocess, "run", _cannot_run)
    config = tmp_path / "config.yaml"
    config.write_text("browser: none\n", encoding="utf-8")

    code, out = _doctor(monkeypatch, capsys, config)

    assert code == 1
    assert "bad executable" in out


@pytest.mark.parametrize("content", ["browser: [unclosed\n", "- a\n- list\n", "browser: 5\n"])
def test_broken_config_is_reported_without_crashing(content, managed_bin, monkeypatch, capsys, tmp_path):
    _install(*TOOLS)
    config = tmp_path / "config.yaml"
    config.write_text(content, encoding="utf-8")

    code, out = _doctor(monkeypatch, capsys, config)

    assert code == 0
    assert "cannot be read" in out
    assert config.read_text(encoding="utf-8") == content
