#!/usr/bin/env python3
"""TermTube entry point."""

from __future__ import annotations

import argparse
import atexit
import contextlib
import importlib
import os
import signal
import sys
from pathlib import Path

# ``python src/main.py`` puts src/ on the path, not the project root the imports below need.
sys.path.insert(0, str(Path(__file__).parent.parent))


# Managed tools win over system copies.
from src.plat import ProcessRegistry, get_config_dir, get_deps_bin
from src.shutdown import ExitRequest
from src.strings import text as ui
from src.tuning import KILL_TIMEOUT_S

_deps_bin = get_deps_bin()
if _deps_bin.is_dir():
    os.environ["PATH"] = str(_deps_bin) + os.pathsep + os.environ.get("PATH", "")

_VERSION = (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()


def _supports_color() -> bool:
    """Honors NO_COLOR and TERM=dumb."""
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _c(code: str, text: str, *, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def _untrusted_dir_message(exc: PermissionError) -> str:
    where = exc.filename or ui("main.temp_dir")
    return ui("main.untrusted_dir", where=where, reason=exc.strerror or ui("main.untrusted_reason"))


_BANNER_WIDTH = 39


def _banner_row(text: str, *, color: bool) -> str:
    pad = (_BANNER_WIDTH - len(text)) // 2
    right = _BANNER_WIDTH - len(text) - pad
    return "  " + _c("1", "\u2502" + " " * pad + text + " " * right + "\u2502", color=color)


def _print_banner(color: bool) -> None:
    line = "\u2500" * _BANNER_WIDTH
    print()
    print("  " + _c("1", "\u250c" + line + "\u2510", color=color))
    print(_banner_row(f"TermTube  {_VERSION}", color=color))
    print(_banner_row(ui("main.tagline"), color=color))
    print("  " + _c("1", "\u2514" + line + "\u2518", color=color))
    print()


def _print_option(flags: str, meta: str, desc: str, *, color: bool) -> None:
    meta_str = _c("33", meta, color=color) if meta else ""
    lhs = f"  {_c('36', flags, color=color)}" + (f" {meta_str}" if meta_str else "")
    lhs_plain = f"  {flags}" + (f" {meta}" if meta else "")
    print(lhs + " " * max(1, 34 - len(lhs_plain)) + desc)


_HELP_OPTIONS = (
    ("DIR", "", "main.opt_directory"),
    ("-w, --new-window", "", "main.opt_new_window"),
    ("--config", "FILE", "main.opt_config"),
    ("--debug", "[LEVEL]", "main.opt_debug"),
    ("--doctor", "", "main.opt_doctor"),
    ("--update", "", "main.opt_update"),
    # Handled by the ``termtube`` / ``termtube.cmd`` launchers before Python starts, so the parser has no such flag.
    ("--uninstall", "", "main.opt_uninstall"),
    ("--version", "", "main.opt_version"),
    ("-h, --help", "", "main.opt_help"),
)


def _print_help() -> None:
    color = _supports_color()
    _print_banner(color)

    prog = _c("1;32", "termtube", color=color)
    opts = _c("36", "[OPTIONS]", color=color)
    print(f"  {_c('1', ui('main.usage'), color=color)}  {prog} {opts} {_c('33', '[DIR]', color=color)}")
    print()

    print("  " + _c("1", ui("main.options"), color=color))
    for flags, meta, key in _HELP_OPTIONS:
        _print_option(flags, meta, ui(key), color=color)
    print()

    print("  " + _c("1", ui("main.paths"), color=color))
    shown = str(get_config_dir() / "config.yaml")
    print(f"    {_c('2', ui('main.config_label'), color=color)}  {_c('36', shown, color=color)}")
    print()

    print("  " + _c("2", ui("main.browser_setup"), color=color))
    print()


def _migrate_legacy_windows_paths() -> None:
    r"""Move history/playlists from the old ~/.config/TermTube to %APPDATA%\TermTube (Windows only)."""
    if sys.platform != "win32":
        return
    correct = get_config_dir()
    legacy  = Path.home() / ".config" / "TermTube"
    if not legacy.exists():
        return
    for name in ("history.json", "playlists.json"):
        old = legacy / name
        new = correct / name
        if old.exists() and not new.exists():
            try:
                new.parent.mkdir(parents=True, exist_ok=True)
                old.rename(new)
            except OSError:
                pass


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="termtube",
        description=ui("main.description"),
        add_help=False,
    )
    parser.add_argument("directory", nargs="?", metavar="DIR", help=ui("main.opt_directory"))
    parser.add_argument("-w", "--new-window", action="store_true", help=ui("main.opt_new_window"))
    # Passed by --new-window only: a window opened by macOS does not start in the caller's folder.
    parser.add_argument("--cwd", help=argparse.SUPPRESS)
    parser.add_argument("--config", metavar="FILE", help=ui("main.opt_config"))
    parser.add_argument(
        "--debug",
        nargs="?",
        const="ALL",
        metavar="LEVEL",
        choices=["ALL", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help=ui("main.arg_debug"),
    )
    parser.add_argument("--doctor", action="store_true", help=ui("main.opt_doctor"))
    parser.add_argument("--version", action="store_true", help=ui("main.opt_version"))
    parser.add_argument("--update", action="store_true", help=ui("main.opt_update"))
    parser.add_argument("-h", "--help", action="store_true", help=ui("main.opt_help"))
    return parser


def _run_command(args: argparse.Namespace) -> int | str | None:
    """Run the one-shot command ``args`` asks for and return its exit code; None means start the app."""
    if args.version:
        print(f"TermTube {_VERSION}")
        return 0

    if args.doctor:
        from src import doctor
        return doctor.run(_VERSION, args.config)

    if args.update:
        from src.updater import self_update
        color = _supports_color()
        print(_c("1", ui("main.updating"), color=color))
        return 0 if self_update() else 1

    if args.new_window:
        return _open_window(args)
    return None


def _open_window(args: argparse.Namespace) -> int | str:
    """Start TermTube in a new terminal window with the same folder, config and logging, paths made absolute."""
    from src import local_files, terminals

    config = os.path.abspath(args.config) if args.config else None
    forwarded = ["--config", config] if config else []
    if args.debug:
        forwarded += ["--debug", args.debug]
    folder = str(local_files.launch_dir())
    forwarded += [folder] if args.directory is not None else ["--cwd", folder]
    return 0 if terminals.open_window(forwarded, config) else ui("main.no_window")


def _load_config(args: argparse.Namespace):
    """Check the required tools and read the config; exits 1 when a tool is missing."""
    from src import logger
    from src.deps import check_dependencies
    logger.debug("Running dependency check")
    if not check_dependencies():
        logger.error("Dependency check failed; exiting")
        sys.exit(1)

    from src.config import Config
    config = Config(args.config)
    logger.stage("config loaded")
    logger.debug("Config loaded from %s", config.path)
    return config


def _has_terminal() -> bool:
    return all(stream is not None and stream.isatty() for stream in (sys.stdin, sys.stdout))


def _create_app(config):
    # Must precede Textual: textual_image probes the terminal at import, which fails once Textual's I/O threads run.
    with contextlib.suppress(ImportError):
        importlib.import_module("textual_image.widget")

    try:
        from src.tui.app import TermTubeApp
        return TermTubeApp(config)
    except PermissionError as exc:  # player.py resolves the IPC directory at import and refuses an untrusted one
        print(_untrusted_dir_message(exc), file=sys.stderr)
        sys.exit(1)


def _emergency_cleanup() -> None:
    """Kill children, close mpv sockets, drop incognito files, cancel yt-dlp work; each step runs if another fails."""
    try:
        ProcessRegistry.get().kill_all(timeout=KILL_TIMEOUT_S)
    except Exception:
        pass
    try:
        from src.player import close_all_sockets
        close_all_sockets()
    except Exception:
        pass
    try:
        thumbnail = sys.modules.get("src.ui.thumbnail")
        if thumbnail:
            thumbnail.discard_private()
    except Exception:
        pass
    try:
        ytdlp = sys.modules.get("src.ytdlp")  # never imported means nothing to cancel; importing it costs 170 ms
        if ytdlp:
            ytdlp.cancel_all()
    except Exception:
        pass


def _final_cleanup() -> None:
    """For a forced exit, which skips ``atexit``: kill the children, then write what the stores still hold."""
    _emergency_cleanup()
    from src import store
    store.flush_all()


def _install_exit_handlers(app) -> ExitRequest:
    atexit.register(_emergency_cleanup)
    exits = ExitRequest(lambda: app.call_later(app.action_quit), _final_cleanup)

    if sys.platform != "win32":
        signal.signal(signal.SIGTERM, exits.on_signal)
        signal.signal(signal.SIGHUP, exits.on_signal)
    return exits


def _apply_folder_args(args: argparse.Namespace) -> None:
    """Point the Local tab at ``--cwd`` or ``DIR``; exits 1 with one line when ``DIR`` cannot be listed."""
    from src import local_files

    if args.cwd:
        with contextlib.suppress(OSError):
            os.chdir(args.cwd)
            local_files.capture_launch_dir()

    if args.directory is not None:
        try:
            local_files.capture_launch_dir(args.directory)
        except ValueError as exc:
            sys.exit(str(exc))


def main() -> None:
    from src import local_files, terminals

    local_files.capture_launch_dir()  # first: the Local tab opens where the user started TermTube
    args = _parser().parse_args(terminals.unpack_args(sys.argv[1:]))

    if args.help:
        _print_help()
        sys.exit(0)

    _apply_folder_args(args)

    from src import logger
    logger.setup(debug=args.debug is not None, level=args.debug or "ALL")
    logger.info("TermTube starting (debug=%s)", args.debug)

    code = _run_command(args)
    if code is not None:
        sys.exit(code)

    _migrate_legacy_windows_paths()

    config = _load_config(args)

    # Started with no terminal (an old macOS app bundle did this), Textual reads end-of-file forever at 100% CPU.
    if not _has_terminal():
        sys.exit(ui("main.no_terminal"))  # a str exit prints to stderr and exits 1

    app = _create_app(config)
    app.exits = _install_exit_handlers(app)

    try:
        app.run()
    except KeyboardInterrupt:
        pass

    if args.debug:
        log_path = logger.log_file()
        if log_path:
            print(ui("main.logs_saved", path=log_path))
    if app.exits.code is not None:
        sys.exit(app.exits.code)


if __name__ == "__main__":
    main()
