"""Linux has no mpv download: the installer links an installed mpv that can decode on the graphics card.

The mpvs here are shell scripts that answer ``--hwdec=help``; sudo and the real package manager are never run.
"""

import sys

import pytest

from src import bootstrap, linux_mpv

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux-only code; symlinks need privileges on Windows")

DISTRO_HELP = "Valid values (with alternative full names):\n  nvdec (h264-nvdec)\n  vaapi (vp9-vaapi)\n"
# What Homebrew's Linux mpv answers: no NVDEC, VA-API or VDPAU.
VULKAN_ONLY_HELP = "Valid values (with alternative full names):\n  vulkan (h264-vulkan)\n  v4l2m2m-copy\n  auto-safe\n"


def _fake_mpv(path, hwdec_help):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\ncat <<'END'\n{hwdec_help}END\n", encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def linux(tmp_path, monkeypatch):
    """A machine with no mpv yet: ``distro`` and ``brew`` are where one would appear."""
    monkeypatch.setattr(bootstrap, "OS_NAME", "linux")
    distro = tmp_path / "usr" / "bin" / "mpv"
    brew = tmp_path / "brew" / "bin" / "mpv"
    bin_dir = tmp_path / "deps" / "bin"
    bin_dir.mkdir(parents=True)
    monkeypatch.setattr(linux_mpv, "DISTRO_MPV", distro)
    monkeypatch.setattr(linux_mpv.shutil, "which", lambda name: str(brew) if name == "mpv" and brew.exists() else None)
    return distro, brew, bin_dir


@pytest.fixture
def sudo(monkeypatch):
    """Records what would be run with sudo, and answers the question with ``answers``."""
    ran: list[list[str]] = []
    answers: list[str] = []
    monkeypatch.setattr(linux_mpv, "_run_install", ran.append)
    monkeypatch.setattr(linux_mpv, "install_command", lambda: ["sudo", "apt-get", "install", "mpv"])
    monkeypatch.setattr(linux_mpv, "_at_a_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda *a: answers.pop(0))
    return ran, answers


def test_the_distro_mpv_is_preferred_over_a_path_mpv_without_hardware_decoders(linux):
    distro, brew, bin_dir = linux
    _fake_mpv(brew, VULKAN_ONLY_HELP)
    _fake_mpv(distro, DISTRO_HELP)
    assert bootstrap._install_mpv(bin_dir) == "system"
    assert (bin_dir / "mpv").resolve() == distro.resolve()


def test_a_path_mpv_with_hardware_decoders_is_used(linux):
    _, brew, bin_dir = linux
    _fake_mpv(brew, DISTRO_HELP)
    assert bootstrap._install_mpv(bin_dir) == "system"
    assert (bin_dir / "mpv").resolve() == brew.resolve()


def test_an_mpv_without_hardware_decoders_is_linked_with_a_warning(linux, capsys):
    _, brew, bin_dir = linux
    _fake_mpv(brew, VULKAN_ONLY_HELP)
    assert bootstrap._install_mpv(bin_dir) == "system"
    assert (bin_dir / "mpv").resolve() == brew.resolve()
    assert "graphics card" in capsys.readouterr().out


def test_without_any_mpv_it_prints_the_command(linux, monkeypatch, capsys):
    monkeypatch.setattr(linux_mpv, "install_command", lambda: ["sudo", "apt-get", "install", "mpv"])
    assert bootstrap._install_mpv(linux[2]) is None
    assert "sudo apt-get install mpv" in capsys.readouterr().out


def test_install_all_replaces_a_link_to_an_mpv_without_hardware_decoders(linux, monkeypatch):
    distro, brew, bin_dir = linux
    (bin_dir / "mpv").symlink_to(_fake_mpv(brew, VULKAN_ONLY_HELP))
    _fake_mpv(distro, DISTRO_HELP)
    monkeypatch.setattr(bootstrap, "TOOLS", {"mpv": bootstrap._install_mpv})
    monkeypatch.setattr(bootstrap, "get_deps_bin", lambda: bin_dir)
    monkeypatch.setattr(bootstrap, "_write_versions", lambda versions: None)
    monkeypatch.setattr(bootstrap, "is_tool_installed", lambda name: True)
    assert bootstrap.install_all()
    assert (bin_dir / "mpv").resolve() == distro.resolve()


def test_a_working_link_is_kept_when_nothing_better_exists(linux):
    _, brew, bin_dir = linux
    (bin_dir / "mpv").symlink_to(_fake_mpv(brew, VULKAN_ONLY_HELP))
    assert not linux_mpv.needs_relink(bin_dir)


def test_sudo_runs_only_after_a_yes(linux, sudo):
    ran, answers = sudo
    answers += ["", "n", "y"]
    for _ in range(3):
        linux_mpv.offer_distro_mpv(linux[2])
    assert ran == [["sudo", "apt-get", "install", "mpv"]]


def test_no_question_when_a_usable_mpv_is_there_or_nobody_is_at_the_terminal(linux, sudo, monkeypatch):
    distro, _, bin_dir = linux
    monkeypatch.setattr(linux_mpv, "_at_a_terminal", lambda: False)
    linux_mpv.offer_distro_mpv(bin_dir)
    monkeypatch.setattr(linux_mpv, "_at_a_terminal", lambda: True)
    _fake_mpv(distro, DISTRO_HELP)
    linux_mpv.offer_distro_mpv(bin_dir)
    assert sudo[0] == []


@pytest.mark.parametrize("offer", [False, True])
def test_only_an_install_that_asks_for_it_offers_sudo(linux, monkeypatch, offer):
    offered = []
    monkeypatch.setattr(linux_mpv, "offer_distro_mpv", offered.append)
    monkeypatch.setattr(bootstrap, "TOOLS", {})
    monkeypatch.setattr(bootstrap, "get_deps_bin", lambda: linux[2])
    bootstrap.install_all(force=True, offer_system=offer)
    assert bool(offered) is offer


@pytest.mark.parametrize(
    "present, command",
    [("apt-get", ["sudo", "apt-get", "install", "mpv"]), ("pacman", ["sudo", "pacman", "-S", "mpv"]), (None, None)],
)
def test_the_install_command_follows_the_package_manager(monkeypatch, present, command):
    monkeypatch.setattr(linux_mpv.shutil, "which", lambda name: f"/usr/bin/{name}" if name == present else None)
    assert linux_mpv.install_command() == command


def test_a_system_mpv_is_linked_and_the_dependency_check_passes(linux, monkeypatch):
    from src import deps, plat

    distro, _, bin_dir = linux
    _fake_mpv(distro, DISTRO_HELP)
    monkeypatch.setattr(plat, "get_deps_bin", lambda: bin_dir)
    assert not plat.is_tool_installed("mpv")
    bootstrap._install_mpv(bin_dir)
    assert plat.is_tool_installed("mpv")
    monkeypatch.setattr(deps, "is_tool_installed", plat.is_tool_installed)
    monkeypatch.setattr(deps, "REQUIRED_TOOLS", ["mpv"])
    assert deps.check_dependencies() is True


def test_running_again_replaces_a_stale_link_and_never_links_to_itself(linux, monkeypatch):
    _, brew, bin_dir = linux
    _fake_mpv(brew, DISTRO_HELP)
    (bin_dir / "mpv").symlink_to(bin_dir / "gone")
    assert bootstrap._install_mpv(bin_dir) == "system"
    assert (bin_dir / "mpv").resolve() == brew.resolve()
    # PATH now leads to the managed link itself (main.py prepends the managed dir)
    monkeypatch.setattr(linux_mpv.shutil, "which", lambda name: str(bin_dir / "mpv"))
    assert bootstrap._install_mpv(bin_dir) == "system"
    assert (bin_dir / "mpv").resolve() == brew.resolve()


def test_a_real_file_in_the_managed_dir_is_left_alone(linux):
    distro, _, bin_dir = linux
    _fake_mpv(distro, DISTRO_HELP)
    (bin_dir / "mpv").write_text("user placed", encoding="utf-8")
    assert bootstrap._install_mpv(bin_dir) == "system"
    assert (bin_dir / "mpv").read_text(encoding="utf-8") == "user placed" and not (bin_dir / "mpv").is_symlink()


def test_every_later_install_still_warns_about_an_mpv_without_hardware_decoders(linux, monkeypatch, capsys):
    _, brew, bin_dir = linux
    (bin_dir / "mpv").symlink_to(_fake_mpv(brew, VULKAN_ONLY_HELP))
    monkeypatch.setattr(bootstrap, "TOOLS", {"mpv": bootstrap._install_mpv})
    monkeypatch.setattr(bootstrap, "get_deps_bin", lambda: bin_dir)
    monkeypatch.setattr(bootstrap, "is_tool_installed", lambda name: True)
    assert bootstrap.install_all()
    out = capsys.readouterr().out
    assert "graphics card" in out and "already installed" in out


def test_an_update_never_asks_for_or_runs_sudo(linux, monkeypatch):
    from src import updater

    called: list = []
    monkeypatch.setattr(linux_mpv, "offer_distro_mpv", called.append)
    monkeypatch.setattr(linux_mpv, "_run_install", called.append)
    monkeypatch.setattr(bootstrap, "TOOLS", {"mpv": bootstrap._install_mpv})
    monkeypatch.setattr(bootstrap, "get_deps_bin", lambda: linux[2])
    monkeypatch.setattr(bootstrap, "_write_versions", lambda versions: None)
    monkeypatch.setattr(updater, "update_ytdlp", lambda **_: True)
    monkeypatch.setattr(updater, "update_app_code", lambda *a, **k: True)
    updater.run_all_updates()
    assert called == []
