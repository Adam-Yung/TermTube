"""Which terminal the desktop shortcut opens, and with what command. Nothing is spawned."""

import subprocess
import sys
from functools import partial

import pytest

from src import plat, terminals

BIN = "/opt/bin/termtube"


def _pretend(monkeypatch, name, installed=()):
    monkeypatch.setattr("src.plat.IS_MACOS", name == "macos")
    monkeypatch.setattr("src.plat.IS_WINDOWS", name == "windows")
    monkeypatch.setattr("src.plat.IS_LINUX", name == "linux")
    found = {n: f"/found/{n}" for n in installed}
    monkeypatch.setattr(terminals, "_find", lambda term: found.get(term.name))


@pytest.fixture
def system(monkeypatch):
    """Pretend to be one OS with a chosen set of terminals installed."""
    return partial(_pretend, monkeypatch)


def test_detected_terminals_come_in_priority_order(system):
    system("linux", ["xterm", "kitty", "gnome-terminal"])
    assert [t.name for t in terminals.detect_installed()] == ["kitty", "gnome-terminal", "xterm"]


def test_auto_tries_every_installed_terminal_in_order(system):
    system("linux", ["gnome-terminal", "kitty"])
    assert terminals.commands("auto", BIN) == [
        ["/found/kitty", BIN],
        ["/found/gnome-terminal", "--", BIN],
    ]


def test_the_chosen_terminal_goes_first_and_auto_stays_as_the_fallback(system):
    system("linux", ["kitty", "konsole"])
    assert terminals.commands("konsole", BIN) == [["/found/konsole", "-e", BIN], ["/found/kitty", BIN]]


@pytest.mark.parametrize("setting", ["alacritty", "/no/such/terminal", "relative/path", "", "{cmd}"])
def test_a_setting_that_cannot_be_used_falls_back_to_auto(system, setting):
    system("linux", ["kitty"])
    assert terminals.custom_command(setting, BIN) is None
    assert terminals.commands(setting, BIN) == [["/found/kitty", BIN]]


def _executable(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")
    path.chmod(0o755)
    return str(path)


def test_a_known_terminal_given_by_path_keeps_its_own_flags(system, tmp_path):
    system("linux")
    path = _executable(tmp_path / "gnome-terminal")
    assert terminals.custom_command(path, BIN) == [path, "--", BIN]


def test_an_unknown_terminal_path_gets_dash_e(system, tmp_path):
    system("linux")
    path = _executable(tmp_path / "my terms" / "st")
    assert terminals.custom_command(path, BIN) == [path, "-e", BIN]


def test_cmd_token_places_the_command(system, tmp_path):
    # The host's own path syntax: a POSIX split would eat a Windows path's backslashes.
    system("windows" if sys.platform == "win32" else "linux")
    path = _executable(tmp_path / "odd.exe")
    assert terminals.custom_command(f"{path} --run {{cmd}} --hold", BIN) == [path, "--run", BIN, "--hold"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no executable bit")
def test_a_file_that_is_not_executable_is_refused(system, tmp_path):
    system("linux")
    (tmp_path / "notes").write_text("", encoding="utf-8")
    (tmp_path / "notes").chmod(0o644)
    assert terminals.custom_command(str(tmp_path / "notes"), BIN) is None


def test_windows_accepts_only_program_files(system, tmp_path):
    system("windows")
    assert terminals.custom_command(_executable(tmp_path / "notes.txt"), BIN) is None
    program = _executable(tmp_path / "st.EXE")
    assert terminals.custom_command(program, BIN) == [program, "-e", BIN]


def test_macos_app_bundles_are_opened(system, tmp_path):
    system("macos")
    for name in ("kitty.app", "Other.app"):
        (tmp_path / name).mkdir()
    kitty, other = str(tmp_path / "kitty.app"), str(tmp_path / "Other.app")
    assert terminals.custom_command(kitty, BIN) == ["open", "-n", kitty, "--args", BIN]
    assert terminals.custom_command(other, BIN) == ["open", "-n", "-a", other, "--args", "-e", BIN]


def test_macos_auto_ends_at_terminal_app_which_the_shell_script_drives(system):
    system("macos", ["wezterm", "terminal"])
    assert terminals.commands("auto", BIN) == [["open", "-n", "/found/wezterm", "--args", "start", "--", BIN], None]
    assert terminals.commands("terminal", BIN)[0] is None


def test_windows_keeps_the_shortcut_behaviour(system):
    system("windows", ["wt", "cmd"])
    assert terminals.commands("auto", BIN) == [["/found/wt", "--", BIN], ["/found/cmd", "/d", "/k", BIN]]


class _Spawns:
    def __init__(self, monkeypatch, failing=()):
        self.calls, self.failing = [], failing
        monkeypatch.setattr(subprocess, "Popen", self)

    def __call__(self, argv, **kwargs):
        self.calls.append(argv)
        if argv[0] in self.failing:
            raise OSError("cannot start")
        return self

    def wait(self, timeout=None):
        raise subprocess.TimeoutExpired("terminal", timeout)


def test_launch_moves_on_when_a_terminal_does_not_start(system, monkeypatch):
    system("linux", ["kitty", "konsole"])
    spawns = _Spawns(monkeypatch, failing=["/found/kitty"])
    assert terminals.launch("auto", BIN) is True
    assert spawns.calls == [["/found/kitty", BIN], ["/found/konsole", "-e", BIN]]


def test_launch_stops_at_terminal_app_without_spawning(system, monkeypatch):
    system("macos", ["terminal"])
    spawns = _Spawns(monkeypatch)
    assert terminals.launch("auto", BIN) is False
    assert spawns.calls == []


def test_main_reads_the_setting_from_the_config(system, monkeypatch, tmp_path):
    system("linux", ["kitty", "konsole"])
    spawns = _Spawns(monkeypatch)
    config = tmp_path / "config.yaml"
    config.write_text("terminal: konsole\n", encoding="utf-8")
    monkeypatch.setattr("src.config._DEFAULT_CONFIG_PATH", config)
    assert terminals.main([BIN]) == 0
    assert spawns.calls == [["/found/konsole", "-e", BIN]]


def test_main_survives_a_config_that_does_not_parse(system, monkeypatch, tmp_path):
    system("linux", ["kitty"])
    spawns = _Spawns(monkeypatch)
    config = tmp_path / "config.yaml"
    config.write_text("a: [unclosed", encoding="utf-8")
    monkeypatch.setattr("src.config._DEFAULT_CONFIG_PATH", config)
    assert terminals.main([BIN]) == 0
    assert spawns.calls == [["/found/kitty", BIN]]


def test_linux_knows_the_default_terminals_of_other_desktops(system):
    system("linux", ["kgx", "mate-terminal", "xdg-terminal-exec"])
    assert terminals.commands("auto", BIN) == [
        ["/found/xdg-terminal-exec", BIN],
        ["/found/kgx", "--", BIN],
        ["/found/mate-terminal", "-x", BIN],
    ]


def test_ptyxis_is_asked_for_a_new_window(system):
    system("linux", ["ptyxis"])
    assert terminals.commands("auto", BIN) == [["/found/ptyxis", "--new-window", "--", BIN]]


def test_no_terminal_at_all_says_why(system, capsys):
    system("linux")
    assert terminals.launch("auto", BIN) is False
    assert "No terminal found" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["linux", "windows"])
def test_terminal_app_is_special_only_on_macos(system, tmp_path, name):
    system(name, ["cmd" if name == "windows" else "kitty"])
    (tmp_path / "Terminal.app").mkdir()
    assert None not in terminals.commands(str(tmp_path / "Terminal.app"), BIN)


def test_a_path_to_terminal_app_is_usable_on_macos(system, tmp_path):
    system("macos")
    app = tmp_path / "Terminal.app"
    app.mkdir()
    assert terminals.usable(str(app))
    assert terminals.commands(str(app), BIN) == [None]


def test_windows_wezterm_uses_the_gui_binary_but_a_path_to_the_cli_still_works(system, tmp_path):
    system("windows")
    assert next(t for t in terminals._WINDOWS if t.name == "wezterm").target == "wezterm-gui"
    cli = _executable(tmp_path / "wezterm.exe")
    assert terminals.custom_command(cli, BIN)[1:3] == ["start", "--"]


def test_the_terminal_outlives_the_launcher_and_gets_a_console_on_windows(monkeypatch):
    monkeypatch.setattr("src.plat.IS_WINDOWS", False)
    assert plat.get_terminal_popen_kwargs() == {"start_new_session": True}
    monkeypatch.setattr("src.plat.IS_WINDOWS", True)
    monkeypatch.setattr(subprocess, "CREATE_NEW_CONSOLE", 16, raising=False)
    monkeypatch.setattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 512, raising=False)
    assert plat.get_terminal_popen_kwargs() == {"creationflags": 528}
