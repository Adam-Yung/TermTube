"""Which terminal the desktop shortcut or app opens TermTube in.

Run as ``python src/terminals.py /path/to/termtube`` by the shortcuts; Settings lists what ``detect_installed`` finds.
``open_window`` opens a new window from the command line.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# Run by path, so the project root is not on the import path yet.
if __package__ in (None, ""):
    sys.path[0] = str(Path(__file__).resolve().parent.parent)

from src import plat
from src.config import Config
from src.strings import text

AUTO = "auto"
_APP_ROOT = Path(__file__).resolve().parent.parent
_ARGS_PREFIX = "--window-args-"
_TOKEN = "{cmd}"
_START_WAIT_S = 2.0
_WINDOWS_PROGRAMS = (".exe", ".cmd", ".bat", ".com")

_ITERM_SCRIPT = (
    "on run argv",
    'tell application "iTerm"',
    "activate",
    "create window with default profile command (item 1 of argv)",
    "end tell",
    "end run",
)


@dataclass(frozen=True)
class Terminal:
    """``args`` go between the program and the command. ``target``: executable name, or macOS bundle name."""

    name: str
    label: str
    target: str
    args: tuple[str, ...] = ()


_MACOS = (
    Terminal("kitty", "kitty", "kitty.app"),
    Terminal("wezterm", "WezTerm", "WezTerm.app", ("start", "--")),
    Terminal("ghostty", "Ghostty", "Ghostty.app", ("-e",)),
    Terminal("iterm2", "iTerm2", "iTerm.app"),
    Terminal("alacritty", "Alacritty", "Alacritty.app", ("-e",)),
    Terminal("terminal", "Terminal", "Terminal.app"),
)
# Terminals that draw images come first, then the distribution's default.
_LINUX = (
    Terminal("kitty", "kitty", "kitty"),
    Terminal("wezterm", "WezTerm", "wezterm", ("start", "--")),
    Terminal("ghostty", "Ghostty", "ghostty", ("-e",)),
    Terminal("foot", "foot", "foot"),
    Terminal("xdg-terminal-exec", "Desktop default", "xdg-terminal-exec"),
    Terminal("x-terminal-emulator", "System default", "x-terminal-emulator", ("-e",)),
    Terminal("ptyxis", "Ptyxis", "ptyxis", ("--new-window", "--")),
    Terminal("kgx", "GNOME Console", "kgx", ("--",)),
    Terminal("gnome-terminal", "GNOME Terminal", "gnome-terminal", ("--",)),
    Terminal("konsole", "Konsole", "konsole", ("-e",)),
    Terminal("xfce4-terminal", "Xfce Terminal", "xfce4-terminal", ("-x",)),
    Terminal("tilix", "Tilix", "tilix", ("-e",)),
    Terminal("mate-terminal", "MATE Terminal", "mate-terminal", ("-x",)),
    Terminal("lxterminal", "LXTerminal", "lxterminal", ("-e",)),
    Terminal("qterminal", "QTerminal", "qterminal", ("-e",)),
    Terminal("terminator", "Terminator", "terminator", ("-x",)),
    Terminal("cosmic-term", "COSMIC Terminal", "cosmic-term", ("-e",)),
    Terminal("alacritty", "Alacritty", "alacritty", ("-e",)),
    Terminal("urxvt", "rxvt-unicode", "urxvt", ("-e",)),
    Terminal("xterm", "xterm", "xterm", ("-e",)),
)
# Only Windows Terminal and cmd start a .cmd file themselves; the others are handed to cmd.
_WINDOWS = (
    Terminal("wt", "Windows Terminal", "wt", ("--",)),
    Terminal("wezterm", "WezTerm", "wezterm-gui", ("start", "--", "cmd.exe", "/d", "/c")),
    Terminal("alacritty", "Alacritty", "alacritty", ("-e", "cmd.exe", "/d", "/c")),
    # /d skips the user's AutoRun registry command, which could otherwise hijack the window.
    Terminal("cmd", "Command Prompt", "cmd", ("/d", "/k")),
)


def _known() -> tuple[Terminal, ...]:
    if plat.IS_MACOS:
        return _MACOS
    return _WINDOWS if plat.IS_WINDOWS else _LINUX


def _find(term: Terminal) -> str | None:
    """Where ``term`` is installed, or None."""
    if not plat.IS_MACOS:
        return shutil.which(term.target)
    bases = (Path("/Applications"), Path.home() / "Applications", Path("/System/Applications/Utilities"))
    return next((str(base / term.target) for base in bases if (base / term.target).is_dir()), None)


def detect_installed() -> list[Terminal]:
    """The installed terminals this module knows how to drive, best first."""
    return [term for term in _known() if _find(term)]


def _command(term: Terminal, where: str, run: list[str]) -> list[str] | None:
    """The argv that opens ``run`` in ``term``; None for Terminal.app, which launch-macos.sh drives."""
    if not plat.IS_MACOS:
        return [where, *term.args, *run]
    if term.name == "terminal":
        return None
    if term.name == "iterm2":
        return ["osascript", *(part for line in _ITERM_SCRIPT for part in ("-e", line)), shlex.join(run)]
    return ["open", "-n", where, "--args", *term.args, *run]


def _split(value: str) -> list[str]:
    if _TOKEN not in value:
        return [value]
    try:
        parts = shlex.split(value, posix=not plat.IS_WINDOWS)
    except ValueError:
        return []
    return [part.strip('"') for part in parts]


def _is_program(path: str) -> bool:
    if plat.IS_MACOS and path.endswith(".app"):
        return os.path.isdir(path)
    if plat.IS_WINDOWS:  # no executable bit: os.access accepts any file
        return os.path.isfile(path) and Path(path).suffix.lower() in _WINDOWS_PROGRAMS
    return os.path.isfile(path) and os.access(path, os.X_OK)


def custom_command(value: str, bin_path: str, *extra: str) -> list[str] | None:
    """The argv for a terminal given by absolute path; None when ``value`` is not a program that exists.

    A known terminal keeps its own flags, any other gets ``-e``; ``{cmd}`` in the value places the command instead.
    """
    parts = _split(value.strip())
    if not parts:
        return None
    program = os.path.expanduser(parts[0])
    if not os.path.isabs(program) or not _is_program(program):
        return None
    is_bundle = plat.IS_MACOS and program.endswith(".app")
    run = [bin_path, *extra]
    if _TOKEN in value:
        rest = [word for part in parts[1:] for word in (run if part == _TOKEN else [part])]
        return ["open", "-n", "-a", program, "--args", *rest] if is_bundle else [program, *rest]
    stem = Path(program).stem.lower()
    for term in _known():
        if stem in (term.name, Path(term.target).stem.lower()):
            return _command(term, program, run)
    return ["open", "-n", "-a", program, "--args", "-e", *run] if is_bundle else [program, "-e", *run]


def _is_terminal_app(value: str) -> bool:
    path = Path(value).expanduser()
    return plat.IS_MACOS and path.name == "Terminal.app" and path.is_absolute() and path.is_dir()


def usable(value: str) -> bool:
    """True when ``value`` is a path to a terminal that ``commands`` will open."""
    value = value.strip()
    return _is_terminal_app(value) or custom_command(value, "termtube") is not None


def commands(setting: str, bin_path: str, *extra: str) -> list[list[str] | None]:
    """What to try, in order: the chosen terminal, then every installed one. None stands for Terminal.app."""
    installed = detect_installed()
    ordered = sorted(installed, key=lambda term: term.name != setting)
    attempts = [_command(term, _find(term), [bin_path, *extra]) for term in ordered]
    if setting == AUTO or any(term.name == setting for term in installed):
        return attempts
    if usable(setting):
        return [custom_command(setting, bin_path, *extra), *attempts]
    print(text("terminals.unusable", value=setting), file=sys.stderr)
    return attempts


def _spawn(argv: list[str], **popen) -> bool:
    """Start ``argv`` detached. False when it cannot start or fails at once."""
    try:
        proc = subprocess.Popen(argv, **popen, **plat.get_terminal_popen_kwargs())
    except OSError as exc:
        print(f"{argv[0]}: {exc}", file=sys.stderr)
        return False
    try:
        return proc.wait(timeout=_START_WAIT_S) == 0
    except subprocess.TimeoutExpired:
        return True


def _start(attempts: list[list[str] | None], **popen) -> bool:
    """Spawn the first attempt that starts; stops with False at Terminal.app (None)."""
    if not attempts:
        print(text("terminals.none_found"), file=sys.stderr)
    for argv in attempts:
        if argv is None:
            return False
        if _spawn(argv, **popen):
            return True
    return False


def _pack(args: list[str]) -> tuple[str, ...]:
    """``args`` as the one word ``unpack_args`` reads; nothing for no arguments."""
    return (_ARGS_PREFIX + json.dumps(args).encode().hex(),) if args else ()


def launch(setting: str, bin_path: str, *extra: str) -> bool:
    """Open TermTube in a terminal. False when none started, or Terminal.app is the one to use."""
    return _start(commands(setting, bin_path, *extra))


def _configured(config_path: str | None = None) -> str:
    try:
        return Config(config_path).terminal
    except Exception as exc:  # a broken config.yaml must not stop the app from opening
        print(exc, file=sys.stderr)
        return AUTO


def open_window(args: list[str], config_path: str | None = None) -> bool:
    """Open TermTube with ``args`` in a new window of the configured terminal. False when none started.

    The window may not start in the caller's directory, so paths in ``args`` must be absolute. The new process must
    read its argv through ``unpack_args``.
    """
    launcher = str(_APP_ROOT / ("termtube.cmd" if plat.IS_WINDOWS else "termtube"))
    packed = _pack(args)
    script = str(_APP_ROOT / "scripts" / "launch-macos.sh")
    terminal_app = ["/usr/bin/env", "TERMTUBE_TERMINAL=terminal", "/bin/bash", script, launcher, *packed]
    env = {name: value for name, value in os.environ.items() if name not in ("TMUX", "TMUX_PANE")}
    attempts = commands(_configured(config_path), launcher, *packed)
    # The caller's shell gets its prompt back, so nothing may log onto it; Windows' new console needs its own handles.
    quiet = {} if plat.IS_WINDOWS else dict.fromkeys(("stdin", "stdout", "stderr"), subprocess.DEVNULL)
    return _start([argv or terminal_app for argv in attempts], env=env, **quiet)


def unpack_args(argv: list[str]) -> list[str]:
    """The arguments ``open_window`` was given, when ``argv`` carries them packed; else ``argv``."""
    if len(argv) != 1 or not argv[0].startswith(_ARGS_PREFIX):
        return argv
    return json.loads(bytes.fromhex(argv[0].removeprefix(_ARGS_PREFIX)))


def main(argv: list[str]) -> int:
    # A shortcut has no folder of the user's own: Windows would start in the install folder.
    return 0 if launch(_configured(), argv[0], *_pack(["--cwd", str(Path.home())])) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
