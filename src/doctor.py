"""``termtube --doctor``: what this install runs on. Reads only: no network, no install offer, no cookies."""

from __future__ import annotations

import platform
import subprocess

from src.deps import REQUIRED_TOOLS
from src.plat import get_config_dir, is_tool_installed, tool_path
from src.strings import text
from src.updater import get_ytdlp_version

_TIMEOUT = 15


def run(version: str, config_file: str | None) -> int:
    """Print the report; 1 if a required tool is missing or does not run, else 0."""
    print(text("doctor.line", name="TermTube", value=version))
    print(text("doctor.line", name="Python", value=platform.python_version()))
    healthy = all([_report_tool(name) for name in REQUIRED_TOOLS])
    ytdlp = get_ytdlp_version()
    print(text("doctor.line", name="yt-dlp", value=ytdlp or text("doctor.missing")))
    _report_config(config_file)
    return 0 if healthy and ytdlp else 1


def _report_tool(name: str) -> bool:
    """Only the managed copy counts, as for the app itself; one on PATH is never asked."""
    path = tool_path(name)
    version, works = _tool_version(name) if is_tool_installed(name) else (text("doctor.missing"), False)
    print(text("doctor.line", name=name, value=version))
    print(text("doctor.detail", value=path))
    return works


def _tool_version(name: str) -> tuple[str, bool]:
    flag = "-version" if name == "ffmpeg" else "--version"
    try:
        done = subprocess.run(
            [str(tool_path(name)), flag], capture_output=True, text=True, errors="replace",
            timeout=_TIMEOUT, check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return text("doctor.broken", reason=exc), False
    return (done.stdout.strip().splitlines() or [text("doctor.unknown")])[0], True


def _report_config(config_file: str | None) -> None:
    path = config_file or get_config_dir() / "config.yaml"
    print(text("doctor.line", name=text("doctor.config"), value=path))
    # A diagnostic must survive whatever a hand-edited file holds, including values of the wrong type.
    try:
        from src.config import Config

        config = Config(config_file, create=False)
        browser = config.resolved_browser() or text("doctor.no_browser")
        terminal = config.terminal
    except Exception as exc:
        reason = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
        print(text("doctor.unreadable", reason=reason))
        return
    print(text("doctor.line", name=text("doctor.browser"), value=browser))
    print(text("doctor.line", name=text("doctor.terminal"), value=terminal))
