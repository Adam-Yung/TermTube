"""Session isolation, orphan detection and the shutdown safety net for mpv."""

import socket
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src import plat
from src.plat import IS_WINDOWS, get_audio_ipc_path, get_video_ipc_path, reap_orphans


def test_shutdown_reaps_players_that_require_a_kill():
    proc = MagicMock()
    proc.poll.return_value = None
    registry = plat.ProcessRegistry()
    registry.register(proc)
    assert registry.kill_all(timeout=0) == 1
    proc.kill.assert_called_once()
    proc.wait.assert_called_once()


@pytest.mark.skipif(IS_WINDOWS, reason="Unix sockets")
def test_audio_and_video_sockets_do_not_collide_between_running_apps(monkeypatch):
    before = get_audio_ipc_path(), get_video_ipc_path()
    monkeypatch.setattr("src.plat.os.getpid", lambda: 999999)
    assert get_audio_ipc_path() != before[0]
    assert get_video_ipc_path() != before[1]


@pytest.mark.skipif(IS_WINDOWS, reason="Unix sockets")
def test_reap_only_quits_dead_owners_private_sockets(monkeypatch):
    runtime = Path(tempfile.mkdtemp(dir="/tmp", prefix="tt-sockets-"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    live = Path(get_audio_ipc_path())
    dead = runtime / "termtube-mpv-999999999-video-3.sock"
    file = runtime / "termtube-mpv-999999999-audio.sock"
    file.touch()
    try:
        with socket.socket(socket.AF_UNIX) as listener, socket.socket(socket.AF_UNIX) as active:
            active.bind(str(live))
            listener.bind(str(dead))
            listener.listen()
            listener.settimeout(1)
            with patch.object(plat.subprocess, "run") as run:
                reap_orphans()
                run.assert_not_called()
            assert live.exists() and file.exists() and not dead.exists()
            with listener.accept()[0] as client:
                assert b'"quit"' in client.recv(100)
    finally:
        for path in (live, dead, file):
            path.unlink(missing_ok=True)
        runtime.rmdir()
