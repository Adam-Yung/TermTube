"""The website's install commands are the README's."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _site_commands() -> set[str]:
    page = (ROOT / "website/src/components/Install.astro").read_text(encoding="utf-8")
    quoted = [line for block in re.findall(r"lines: \[(.*?)\]", page, re.S) for line in re.findall(r'"([^"]+)"', block)]
    return {part.strip() for line in quoted for part in re.split(r"&&|;", line.replace("\\\\", "\\"))}


def _readme_commands() -> set[str]:
    section = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## Install\n")[1].split("\n## ")[0]
    return {line.strip() for block in re.findall(r"```\w*\n(.*?)```", section, re.S) for line in block.splitlines()}


def test_the_site_installs_the_way_the_readme_does():
    commands = _site_commands()
    assert len(commands) >= 4
    assert not commands - _readme_commands()
