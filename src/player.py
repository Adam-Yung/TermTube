"""mpv launch helpers, the headless audio command, the launch loop and the IPC commands sent to a running mpv."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from src import logger, mpv_ipc
from src.plat import (
    ProcessRegistry,
    cleanup_ipc,
    get_ipc_path,
    get_popen_kwargs,
    install_hint,
    terminate_process,
    tool_path,
)
from src.strings import text
from src.tuning import (
    IPC_TIMEOUT_S,
    PLAYER_ATTEMPTS,
    PLAYER_RETRY_S,
    QUIT_TIMEOUT_S,
    STOP_TIMEOUT_S,
)

_INPUT_CONF = """\
# TermTube seek bindings
0 seek 0 absolute-percent
1 seek 10 absolute-percent
2 seek 20 absolute-percent
3 seek 30 absolute-percent
4 seek 40 absolute-percent
5 seek 50 absolute-percent
6 seek 60 absolute-percent
7 seek 70 absolute-percent
8 seek 80 absolute-percent
9 seek 90 absolute-percent
h seek -5
l seek +5
H seek -10
L seek +10
LEFT seek -5
RIGHT seek +5
Ctrl+LEFT seek -10
Ctrl+RIGHT seek +10
q quit
s ignore
S ignore
Ctrl+s ignore
Alt+s ignore
"""

IPC_SOCKET = get_ipc_path()

_temp_input_confs: set[str] = set()


# Keys in the mpv window of a playlist run: the exit code says what was asked. Later lines override earlier ones.
EXIT_NEXT, EXIT_PREV, EXIT_STOP = 10, 11, 12
_SEQUENCE_CONF = f"""\
> quit {EXIT_NEXT}
< quit {EXIT_PREV}
q quit {EXIT_STOP}
CLOSE_WIN quit {EXIT_STOP}
Meta+q quit {EXIT_STOP}
"""


def write_input_conf(*, sequence: bool = False) -> str:
    """Write input.conf to a temp file and return its path. ``sequence`` adds the playlist-run keys."""
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".conf", delete=False, prefix="termtube-mpv-")
    f.write(_INPUT_CONF + (_SEQUENCE_CONF if sequence else ""))
    f.flush()
    f.close()
    _temp_input_confs.add(f.name)
    return f.name


def mpv_exe() -> str | None:
    """The managed mpv, or None. A copy on ``PATH`` is never used."""
    managed = tool_path("mpv")
    return str(managed) if managed.exists() else None


def close_persistent_socket(socket_path: str) -> None:
    """Close the pooled socket for socket_path (call when a track ends)."""
    mpv_ipc.drop_socket(socket_path)


def close_all_sockets() -> None:
    """Close all pooled sockets and delete temp input.conf files (app exit)."""
    mpv_ipc.close_all()
    for path in list(_temp_input_confs):
        remove_input_conf(path)


def remove_input_conf(path: str) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    except OSError:
        return  # keep it for the exit sweep
    _temp_input_confs.discard(path)


def send_ipc_command(cmd: dict, *, socket_path: str = IPC_SOCKET, timeout: float = IPC_TIMEOUT_S) -> dict | None:
    """Send a JSON command to mpv; return the first parsed reply line or None."""
    if logger.is_debug():
        logger.debug("mpv ipc → %s @ %s", cmd.get("command", cmd), socket_path)
    payload = (json.dumps(cmd) + "\n").encode()
    data = mpv_ipc.send_recv(payload, socket_path=socket_path, timeout=timeout)
    for line in data.decode(errors="replace").splitlines():
        line = line.strip()
        if line:
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return None


class PlaybackControls:
    """Ordered transport keys for one playback session. The worker returns as soon as the queue empties."""

    def __init__(self, socket_path: str) -> None:
        self._socket = socket_path
        self._pending: deque[list] | None = deque()
        self._lock = threading.Lock()
        self._running = False

    def send(self, owner, command: list) -> None:
        with self._lock:
            if self._pending is None:
                return
            self._pending.append(command)
            if self._running:
                return
            self._running = True
        owner.run_worker(self._drain, thread=True, group="mpv-controls")

    def close(self) -> None:
        with self._lock:
            self._pending = None

    def _drain(self) -> None:
        while True:
            with self._lock:
                if not self._pending:
                    self._running = False
                    return
                command = self._pending.popleft()
            send_ipc_command({"command": command}, socket_path=self._socket)


def video_decoding(*, socket_path: str) -> list:
    """``[hwdec-current, video-format]``: the hardware decoder in use ("no" for software) and the codec."""
    return mpv_ipc.get_properties(("hwdec-current", "video-format"), socket_path=socket_path, first_id=100)


def poll_audio_properties(*, socket_path: str = IPC_SOCKET) -> mpv_ipc.PollResult:
    """Return (time_pos, duration, is_paused) from one batched IPC round trip."""
    return mpv_ipc.poll(socket_path=socket_path)


_MPV_ERROR_HINTS: tuple[tuple[str, str], ...] = (
    ("could not open/read", "player.error_network"),
    ("http error 403", "player.error_denied"),
    ("http error 429", "player.error_rate_limited"),
    ("no video", "player.error_no_video"),
    ("no audio", "player.error_no_audio"),
    ("connection refused", "player.error_refused"),
    ("timed out", "player.error_timeout"),
    ("does not exist", "player.error_not_found"),
    ("drm", "player.error_drm"),
    ("login required", "player.error_login"),
    ("private video", "player.error_private"),
    ("age-restricted", "player.error_age"),
)


def friendly_mpv_error(raw: str) -> str:
    """Map mpv or yt-dlp stderr to a short message; unknown text is truncated to 100 characters."""
    lower = raw.lower()
    for pattern, friendly in _MPV_ERROR_HINTS:
        if pattern in lower:
            return text(friendly)
    return raw[:100]


def debug_log_path(name: str) -> str | None:
    """Beside the app's --debug log, so a failed mpv can explain itself. None unless --debug is on."""
    log = logger.log_file() if logger.is_debug() and not logger.is_private() else None
    return str(log.with_name(f"{log.stem}-{name}.log")) if log else None


def log_args(path: str | None) -> list[str]:
    """mpv flags that write its own log to ``path``; the one place both players add them."""
    return ["--msg-level=all=info", f"--log-file={path}"] if path else []


def start_args(start: float | None) -> list[str]:
    """mpv flag that starts playback ``start`` seconds in; the one place both players add it."""
    return [f"--start={int(start)}"] if start else []


def source_args(source: str) -> list[str]:
    """For a file on disk: mpv must not follow references inside it (an `#EXTM3U` "song.mp3" naming a URL)."""
    return [] if source.startswith(("http://", "https://")) else ["--access-references=no"]


def audio_command(
    exe: str,
    *,
    input_conf: str,
    socket_path: str,
    title: str = "",
    stream_url: str | None = None,
    page_url: str = "",
    ytdl_format: str = "",
    mpv_log: str | None = None,
    start: float | None = None,
) -> list[str]:
    """Build the headless mpv command for background audio. ``mpv_log`` makes mpv write a verbose log file there.

    With ``stream_url`` mpv plays it directly. Without one, mpv resolves ``page_url``
    itself through its yt-dlp hook, using ``ytdl_format``, without browser cookies.
    """
    cmd = [
        exe,
        f"--input-conf={input_conf}",
        f"--input-ipc-server={socket_path}",
        "--no-video",
        "--force-window=no",
        "--no-input-terminal",
        "--msg-level=all=error",
        "--cache=yes",
        "--demuxer-max-bytes=150M",
        "--demuxer-readahead-secs=30",
    ]
    if title:
        cmd += [f"--title={title}", f"--force-media-title={title}"]
    cmd += log_args(mpv_log) + start_args(start)
    if stream_url:
        return cmd + ["--no-ytdl", *source_args(stream_url), "--", stream_url]
    cmd.append(f"--ytdl-format={ytdl_format or 'ba/b'}")
    return cmd + ["--", page_url]


# mpv exit codes: 0 end of file, 3 killed by a signal, 4 quit by command.
_EXIT_EOF, _EXIT_SIGNAL, _EXIT_QUIT = 0, 3, 4


@dataclass(frozen=True)
class MpvOutcome:
    """How the loop ended: ``ok`` (exit 0, 4, run codes), ``killed`` (3), ``stale``, ``failed`` or ``launch_error``."""

    status: str
    returncode: int | None = None
    stderr: str = ""
    message: str = ""


def _spawn(cmd: list[str], *, headless: bool, capture_stderr: bool) -> subprocess.Popen | MpvOutcome:
    """Start mpv; a ``launch_error`` outcome when it cannot be started."""
    try:
        return subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE if capture_stderr else subprocess.DEVNULL,
            text=capture_stderr,
            encoding="utf-8" if capture_stderr else None,
            errors="replace" if capture_stderr else None,
            **get_popen_kwargs(headless=headless),
        )
    except FileNotFoundError:
        return MpvOutcome("launch_error", message=text("player.mpv_missing", hint=install_hint("mpv")))
    except OSError as exc:
        return MpvOutcome("launch_error", message=text("player.launch_failed", error=exc))


def stop_mpv(proc: subprocess.Popen | None, socket_path: str) -> None:
    """Let the UI move on while the old session shuts down on its own socket."""
    if proc is not None:
        threading.Thread(target=_stop_player, args=(proc, socket_path), daemon=True, name="mpv-stop").start()


def _stop_player(proc: subprocess.Popen, socket_path: str) -> None:
    try:
        send_ipc_command({"command": ["quit"]}, socket_path=socket_path, timeout=QUIT_TIMEOUT_S)
    finally:
        terminate_process(proc, timeout=STOP_TIMEOUT_S)
        close_persistent_socket(socket_path)
        cleanup_ipc(socket_path)


def _wait_for_exit(proc: subprocess.Popen, attempt: int, is_stale, on_spawn) -> str:
    """Keep the child registered until it exits, even if the session went away during Popen."""
    registry = ProcessRegistry.get()
    registry.register(proc)
    try:
        if is_stale():
            return ""
        if on_spawn:
            on_spawn(proc, attempt)
        if is_stale():
            return ""
        _, err = proc.communicate()
        return (err or "").strip()
    finally:
        if proc.returncode is None:
            terminate_process(proc, timeout=STOP_TIMEOUT_S)
            if proc.stderr:
                proc.stderr.close()
        registry.unregister(proc)


def _normal_exit(returncode: int | None) -> str | None:
    """The outcome status of an exit that is not retried, or None for an abnormal one."""
    if returncode in (_EXIT_EOF, _EXIT_QUIT, EXIT_NEXT, EXIT_PREV, EXIT_STOP):
        return "ok"
    if returncode == _EXIT_SIGNAL:
        return "killed"
    return None


def run_mpv_with_retries(
    build_cmd: Callable[[int], list[str]],
    *,
    headless: bool,
    is_stale: Callable[[], bool],
    on_spawn: Callable[[subprocess.Popen, int], None] | None = None,
    on_retry: Callable[[int], None] | None = None,
    capture_stderr: bool = False,
    max_attempts: int = PLAYER_ATTEMPTS,
    retry_delay: float = PLAYER_RETRY_S,
) -> MpvOutcome:
    """Run mpv to completion, relaunching after an abnormal exit. Blocks the calling worker thread.

    ``build_cmd(attempt)`` returns the command line; later attempts should re-resolve an expired stream URL.
    ``is_stale`` is checked before each launch and after each exit. ``on_spawn`` runs once the process is
    registered with ``ProcessRegistry``; the process is unregistered when it exits.
    """
    for attempt in range(1, max_attempts + 1):
        if is_stale():
            return MpvOutcome("stale")
        cmd = build_cmd(attempt)
        if is_stale():  # building a retry resolves the stream again, which can take many seconds
            return MpvOutcome("stale")
        proc = _spawn(cmd, headless=headless, capture_stderr=capture_stderr)
        if isinstance(proc, MpvOutcome):
            return proc
        stderr = _wait_for_exit(proc, attempt, is_stale, on_spawn)
        if is_stale():
            return MpvOutcome("stale", proc.returncode, stderr)
        status = _normal_exit(proc.returncode)
        if status:
            return MpvOutcome(status, proc.returncode, stderr)
        if attempt == max_attempts:
            logger.warning(
                "mpv failed after %d attempts (rc=%s): %s",
                max_attempts, proc.returncode, stderr or "(no stderr output)",
            )
            return MpvOutcome("failed", proc.returncode, stderr)
        logger.debug("mpv retry %d/%d (rc=%s): %s", attempt, max_attempts, proc.returncode, stderr)
        if on_retry:
            on_retry(attempt)
        time.sleep(retry_delay)
    return MpvOutcome("failed")
