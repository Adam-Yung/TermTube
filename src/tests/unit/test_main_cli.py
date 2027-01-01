"""Tests for the command-line entry points in src/main.py."""

import builtins
import sys
from functools import partial

import pytest

from src import main


@pytest.mark.parametrize("flag", ["--clear-cache", "--clear-history", "--browser-help", "--test", "--level"])
def test_removed_flag_is_rejected_and_not_listed(flag, monkeypatch, capsys):
    main._print_help()
    assert flag not in capsys.readouterr().out
    with pytest.raises(SystemExit) as exit_info:
        main._parser().parse_args([flag])
    assert exit_info.value.code == 2


def test_help_lists_debug_level_doctor_and_uninstall(capsys):
    main._print_help()
    out = capsys.readouterr().out
    assert all(flag in out for flag in ("[LEVEL]", "--doctor", "--uninstall"))


@pytest.mark.parametrize(
    ("argv", "level"), [([], None), (["--debug"], "ALL"), (["--debug", "WARNING"], "WARNING")]
)
def test_debug_takes_an_optional_level(argv, level):
    assert main._parser().parse_args(argv).debug == level


def test_debug_followed_by_a_non_level_names_the_levels(capsys):
    with pytest.raises(SystemExit):
        main._parser().parse_args(["--debug", "/some/dir"])
    err = capsys.readouterr().err
    assert "/some/dir" in err and "WARNING" in err


def _deny_app_import(real_import, name, *args, **kwargs):
    if name == "src.tui.app":
        raise PermissionError(1, "is owned by another user", "/tmp/termtube-evil")
    return real_import(name, *args, **kwargs)


def test_untrusted_ipc_dir_prints_one_plain_line_and_exits_one(monkeypatch, capsys, tmp_path):
    from src.config import Config

    cfg = Config(path=str(tmp_path / "config.yaml"))
    monkeypatch.setattr(sys, "argv", ["termtube"])
    monkeypatch.setattr("src.deps.check_dependencies", lambda: True)
    monkeypatch.setattr("src.config.Config", lambda *a, **k: cfg)
    monkeypatch.setattr(main, "_has_terminal", lambda: True)
    monkeypatch.delitem(sys.modules, "src.tui.app", raising=False)

    monkeypatch.setattr(builtins, "__import__", partial(_deny_app_import, builtins.__import__))
    with pytest.raises(SystemExit) as exit_info:
        main.main()
    err = capsys.readouterr().err
    assert exit_info.value.code == 1
    assert err.count("\n") == 1 and "ls -ld /tmp/termtube-evil" in err and "Traceback" not in err


def test_no_terminal_exits_one_without_starting_the_app(monkeypatch, tmp_path):
    """A launcher that runs termtube with no terminal (old macOS app bundles did) must not leave it at 100% CPU."""
    import io

    from src.config import Config

    cfg = Config(path=str(tmp_path / "config.yaml"))
    monkeypatch.setattr(sys, "argv", ["termtube"])
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    monkeypatch.setattr("src.deps.check_dependencies", lambda: True)
    monkeypatch.setattr("src.config.Config", lambda *a, **k: cfg)
    monkeypatch.setattr(main, "_create_app", lambda _config: pytest.fail("the app started without a terminal"))
    with pytest.raises(SystemExit) as exit_info:
        main.main()
    # A message as the exit code: Python prints it on stderr and exits with status 1.
    assert "needs a terminal" in exit_info.value.code


def test_help_shows_the_config_file_the_app_reads(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    main._print_help()
    assert str(tmp_path / "TermTube" / "config.yaml") in capsys.readouterr().out


def test_a_missing_folder_is_one_line_and_exit_one_before_the_app(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["termtube", str(tmp_path / "gone")])
    monkeypatch.setattr("src.deps.check_dependencies", lambda: pytest.fail("a bad folder must stop first"))
    with pytest.raises(SystemExit) as exit_info:
        main.main()
    message = exit_info.value.code
    assert str(tmp_path / "gone") in message and "\n" not in message


def test_a_folder_argument_becomes_the_local_root(monkeypatch, tmp_path):
    from src import local_files

    monkeypatch.setattr(sys, "argv", ["termtube", str(tmp_path), "--version"])
    with pytest.raises(SystemExit):
        main.main()
    assert local_files.launch_dir() == tmp_path and local_files.opened_dir()
