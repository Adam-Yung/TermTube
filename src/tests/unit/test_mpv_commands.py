"""The mpv command lines: what a local file, a stream and the terminal flags look like."""

from types import SimpleNamespace

from src import player
from src.tui.screens.watch_modal import WatchModal


def audio(**kwargs):
    return player.audio_command("mpv", input_conf="i.conf", socket_path="sock", **kwargs)


def test_audio_command_keeps_mpv_off_the_tui_terminal_but_lets_errors_through():
    cmd = audio(stream_url="https://cdn/x")
    assert "--no-input-terminal" in cmd and "--no-terminal" not in cmd
    assert "--msg-level=all=error" in cmd


def test_a_direct_url_or_file_uses_no_ytdl_and_no_format():
    cmd = audio(stream_url="C:\\music\\tone.wav")
    assert "--no-ytdl" in cmd and not any(c.startswith("--ytdl-format") for c in cmd)
    assert cmd[-2:] == ["--", "C:\\music\\tone.wav"]


def test_a_page_url_still_asks_mpv_to_resolve_it():
    cmd = audio(page_url="https://www.youtube.com/watch?v=AAAAAAAAAAA", ytdl_format="ba/b")
    assert "--ytdl-format=ba/b" in cmd and "--no-ytdl" not in cmd


def test_the_video_player_plays_a_local_file_directly():
    host = SimpleNamespace(_socket="sock")
    cmd = WatchModal._build_command(host, "mpv", "i.conf", "t", ["/videos/a.mp4"], "/videos/a.mp4", "bv+ba/b", [])
    assert "--no-ytdl" in cmd and cmd[-2:] == ["--", "/videos/a.mp4"]
    assert not any(c.startswith("--ytdl-format") for c in cmd)


def test_mpv_log_is_only_added_when_asked_and_stays_before_the_target():
    assert not any(c.startswith("--log-file") for c in audio(stream_url="x"))
    cmd = audio(stream_url="x", mpv_log="/tmp/mpv.log")
    assert "--log-file=/tmp/mpv.log" in cmd and "--msg-level=all=info" in cmd
    assert cmd.index("--log-file=/tmp/mpv.log") < cmd.index("--")


def test_debug_keeps_an_mpv_log_for_the_video_player_too(monkeypatch, tmp_path):
    from src import logger
    from src.tui.screens.watch_command import build_command

    monkeypatch.setattr(logger, "is_debug", lambda: True)
    monkeypatch.setattr(logger, "log_file", lambda: tmp_path / "run.log")
    for urls in (["/videos/a.mp4"], None):
        cmd = build_command("mpv", input_conf="i", socket_path="s", title="t", urls=urls, page_url="p", fmt="f")
        log_at = cmd.index(f"--log-file={tmp_path / 'run-mpv-video.log'}")
        assert log_at > cmd.index("--msg-level=all=no") and cmd[log_at - 1] == "--msg-level=all=info"
        assert log_at < cmd.index("--")


def test_without_debug_mpv_writes_no_log(monkeypatch):
    from src import logger
    from src.tui.screens.watch_command import build_command

    monkeypatch.setattr(logger, "is_debug", lambda: False)
    cmd = build_command("mpv", input_conf="i", socket_path="s", title="t", urls=["/a.mp4"], page_url="", fmt="f")
    assert not [a for a in cmd if a.startswith("--log-file")]


def test_the_video_player_asks_for_hardware_decoding(monkeypatch):
    from src.tui.screens import watch_command

    monkeypatch.setattr(watch_command.plat, "IS_LINUX", False)
    cmd = watch_command.build_command(
        "mpv", input_conf="i", socket_path="s", title="t", urls=["/a.mp4"], page_url="", fmt="f"
    )
    assert "--hwdec=auto-safe" in cmd[:cmd.index("--")]


def test_on_linux_mpv_is_not_left_to_pick_vulkan_decoding(monkeypatch):
    """On an NVIDIA 580 driver `auto-safe` chose vulkan, which decoded VP9 as corrupt blocks; nvdec was clean."""
    from src.tui.screens import watch_command

    monkeypatch.setattr(watch_command.plat, "IS_LINUX", True)
    cmd = watch_command.build_command(
        "mpv", input_conf="i", socket_path="s", title="t", urls=["/a.mp4"], page_url="", fmt="f"
    )
    hwdec = next(c for c in cmd if c.startswith("--hwdec=")).split("=")[1].split(",")
    assert "vulkan" not in hwdec and "auto-safe" not in hwdec
    assert {"vaapi", "nvdec"} <= set(hwdec)  # not tied to one vendor's card


def test_mpv_is_never_handed_browser_cookies(tmp_path):
    from src import player
    from src.config import Config
    from src.tui.audio_launch import _AudioCommand
    from src.tui.screens.watch_command import build_command

    cfg = Config(path=str(tmp_path / "config.yaml"))
    cfg.set("browser", "chrome")
    audio = _AudioCommand(exe="mpv", input_conf="i", socket_path="s", entry={"id": "dQw4w9WgXcQ"}, config=cfg,
                         ytdl_format="ba", url=None, start=None)(1)
    video = build_command("mpv", input_conf="i", socket_path="s", title="t", urls=None, page_url="p", fmt="f")
    for cmd in (audio, video):
        assert not [a for a in cmd if "cookies" in a or a.startswith("--ytdl-raw-options")]
    assert not hasattr(player, "cookie_args_to_ytdl_raw")


def test_a_system_mpv_is_never_used(tmp_path, monkeypatch):
    """Not one on PATH, nor mpv.net on Windows, which opens a window on every audio play."""
    system, managed = tmp_path / "system", tmp_path / "managed" / "mpv"
    for exe in (system / "mpv", system / "mpv.exe", system / "Programs" / "mpv.net" / "mpvnet.exe"):
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"")
        exe.chmod(0o755)
    monkeypatch.setenv("PATH", str(system))
    monkeypatch.setenv("LOCALAPPDATA", str(system))
    monkeypatch.setattr(player, "tool_path", lambda name: managed)
    assert player.mpv_exe() is None
    managed.parent.mkdir()
    managed.write_bytes(b"")
    assert player.mpv_exe() == str(managed)
