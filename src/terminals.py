"""Which terminal the desktop shortcut or app opens TermTube in.

Run as ``python src/terminals.py /path/to/termtube`` by the shortcuts; Settings lists what ``detect_installed`` finds.
"""

from __future__ import annotations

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
_TOKEN = "{cmd}"
_START_WAIT_S = 2.0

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
    Terminal("x-terminal-emulator", "System default", "x-terminal-emulator", ("-e",)),
    Terminal("ptyxis", "Ptyxis", "ptyxis", ("--",)),
    Terminal("gnome-terminal", "GNOME Terminal", "gnome-terminal", ("--",)),
    Terminal("konsole", "Konsole", "konsole", ("-e",)),
    Terminal("xfce4-terminal", "Xfce Terminal", "xfce4-terminal", ("-x",)),
    Terminal("tilix", "Tilix", "tilix", ("-e",)),
    Terminal("alacritty", "Alacritty", "alacritty", ("-e",)),
    Terminal("xterm", "xterm", "xterm", ("-e",)),
)
# Only Windows Terminal and cmd start a .cmd file themselves; the others are handed to cmd.
_WINDOWS = (
    Terminal("wt", "Windows Terminal", "wt", ("--",)),
    Terminal("wezterm", "WezTerm", "wezterm", ("start", "--", "cmd.exe", "/d", "/c")),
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


def _command(term: Terminal, where: str, bin_path: str) -> list[str] | None:
    """The argv that opens ``bin_path`` in ``term``; None for Terminal.app, which launch-macos.sh drives."""
    if not plat.IS_MACOS:
        return [where, *term.args, bin_path]
    if term.name == "terminal":
        return None
    if term.name == "iterm2":
        return ["osascript", *(part for line in _ITERM_SCRIPT for part in ("-e", line)), bin_path]
    return ["open", "-n", where, "--args", *term.args, bin_path]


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
    return os.path.isfile(path) and os.access(path, os.X_OK)


def custom_command(value: str, bin_path: str) -> list[str] | None:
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
    if _TOKEN in value:
        rest = [bin_path if part == _TOKEN else part for part in parts[1:]]
        return ["open", "-n", "-a", program, "--args", *rest] if is_bundle else [program, *rest]
    stem = Path(program).stem.lower()
    for term in _known():
        if stem == Path(term.target).stem.lower():
            return _command(term, program, bin_path)
    return ["open", "-n", "-a", program, "--args", "-e", bin_path] if is_bundle else [program, "-e", bin_path]


def commands(setting: str, bin_path: str) -> list[list[str] | None]:
    """What to try, in order: the chosen terminal, then every installed one. None stands for Terminal.app."""
    chosen = [term for term in detect_installed() if term.name == setting]
    rest = [term for term in detect_installed() if term.name != setting]
    attempts = [_command(term, _find(term), bin_path) for term in chosen + rest]
    if not chosen and setting != AUTO:
        custom = custom_command(setting, bin_path)
        if custom or Path(setting).name == "Terminal.app":
            attempts.insert(0, custom)
        else:
            print(text("terminals.unusable", value=setting), file=sys.stderr)
    return attempts


def _spawn(argv: list[str]) -> bool:
    """Start ``argv`` detached. False when it cannot start or fails at once."""
    try:
        proc = subprocess.Popen(argv, **plat.get_terminal_popen_kwargs())
    except OSError as exc:
        print(f"{argv[0]}: {exc}", file=sys.stderr)
        return False
    try:
        return proc.wait(timeout=_START_WAIT_S) == 0
    except subprocess.TimeoutExpired:
        return True


def launch(setting: str, bin_path: str) -> bool:
    """Open TermTube in a terminal. False when none started, or Terminal.app is the one to use."""
    for argv in commands(setting, bin_path):
        if argv is None:
            return False
        if _spawn(argv):
            return True
    return False


def _configured() -> str:
    try:
        return Config().terminal
    except Exception as exc:  # a broken config.yaml must not stop the app from opening
        print(exc, file=sys.stderr)
        return AUTO


def main(argv: list[str]) -> int:
    return 0 if launch(_configured(), argv[0]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
