"""Tests for the command-line entry points in src/main.py."""

import builtins
import sys
from functools import partial

import pytest

from src import history, main, search_history


def test_clear_history_erases_and_exits_zero(temp_history, temp_search_history, monkeypatch, capsys):
    history.add({"id": "a"})
    search_history.add("cats")
    monkeypatch.setattr(sys, "argv", ["termtube", "--clear-history"])
    with pytest.raises(SystemExit) as exit_info:
        main.main()
    assert exit_info.value.code == 0
    assert history.all_entries() == []
    assert search_history.all_queries() == []
    assert "cleared" in capsys.readouterr().out


def test_help_lists_clear_history(capsys):
    main._print_help()
    assert "--clear-history" in capsys.readouterr().out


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
