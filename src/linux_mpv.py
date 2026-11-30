"""mpv on Linux: link an installed build that decodes video on the graphics card, or offer the distribution's.

Stdlib only, like ``src.bootstrap`` which calls it.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import sys
from pathlib import Path

DISTRO_MPV = Path("/usr/bin/mpv")

# The decoder APIs of the Intel, AMD and NVIDIA drivers. A build with none of them leaves video to the processor.
_HW_DECODERS = {"nvdec", "vaapi", "vdpau"}
_PACKAGE_MANAGERS = (("apt-get", "install"), ("dnf", "install"), ("pacman", "-S"), ("zypper", "install"))


def has_hw_decoder(mpv: Path) -> bool:
    """True if this build lists a hardware decoder. Needs no display and no video."""
    try:
        done = subprocess.run(
            [str(mpv), "--no-config", "--hwdec=help"], capture_output=True, text=True, errors="replace", timeout=20
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return any(line.split()[0] in _HW_DECODERS for line in done.stdout.splitlines() if line.strip())


def _candidates(bin_dir: Path) -> list[Path]:
    """Installed mpvs, the distribution's first: a Homebrew or hand-built one on PATH often lacks the decoders."""
    found: list[Path] = []
    for path in (str(DISTRO_MPV), shutil.which("mpv")):
        if not path or not Path(path).exists():
            continue
        target = Path(path).resolve()
        if target.parent != bin_dir.resolve() and target not in found:  # PATH can lead to our own link
            found.append(target)
    return found


def _best(bin_dir: Path) -> tuple[Path | None, bool]:
    """The mpv to use and whether it decodes in hardware."""
    candidates = _candidates(bin_dir)
    for candidate in candidates:
        if has_hw_decoder(candidate):
            return candidate, True
    return (candidates[0] if candidates else None), False


def needs_relink(bin_dir: Path) -> bool:
    """The managed link leads to an mpv without hardware decoders while one with them is installed."""
    link = bin_dir / "mpv"
    return link.is_symlink() and not has_hw_decoder(link) and _best(bin_dir)[1]


def install_command() -> list[str] | None:
    for manager, verb in _PACKAGE_MANAGERS:
        if shutil.which(manager):
            return ["sudo", manager, verb, "mpv"]
    return None


def _print_how_to_install() -> None:
    command = install_command()
    print("    Install your distribution's mpv, then run `termtube --update`:", flush=True)
    print(f"      {shlex.join(command) if command else 'install the package named mpv'}", flush=True)
    if command and command[1] == "dnf":
        print("      On Fedora take mpv from RPM Fusion: Fedora's own FFmpeg lacks common video codecs.", flush=True)


def _at_a_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _run_install(command: list[str]) -> None:
    subprocess.run(command, check=False)


def warn_if_software(mpv: Path) -> None:
    """Say that this mpv leaves video to the processor, and how to get one that does not."""
    if has_hw_decoder(mpv):
        return
    print(f"    mpv: {mpv} cannot decode video on the graphics card, so the processor would.", flush=True)
    _print_how_to_install()


def offer_distro_mpv(bin_dir: Path) -> None:
    """Ask to install the distribution's mpv when no installed one decodes in hardware. Never runs sudo unasked."""
    command = install_command()
    if command is None or not _at_a_terminal() or _best(bin_dir)[1]:
        return
    print("    TermTube needs an mpv that can decode video on the graphics card.", flush=True)
    try:
        answer = input(f"    Run `{shlex.join(command)}` now? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return
    if answer in ("y", "yes"):
        _run_install(command)


def _link(bin_dir: Path, target: Path) -> str | None:
    link = bin_dir / "mpv"
    if link.is_symlink():
        link.unlink()
    elif link.exists():
        return "system"  # a real file the user placed there
    try:
        link.symlink_to(target)
    except OSError as exc:
        print(f"    mpv: could not link {target} into {bin_dir}: {exc}", flush=True)
        return None
    return "system"


def use_system_mpv(bin_dir: Path) -> str | None:
    """Link the best installed mpv into the managed bin dir, where the rest of the app looks for it.

    Returns "system", or None when there is no mpv or the link cannot be made.
    """
    target, in_hardware = _best(bin_dir)
    if target is None:
        if (bin_dir / "mpv").exists():  # the only mpv PATH leads to is the one already linked
            return "system"
        print("    mpv: none installed, and there is no download for Linux.", flush=True)
        _print_how_to_install()
        return None
    if not in_hardware:
        warn_if_software(target)
    return _link(bin_dir, target)
