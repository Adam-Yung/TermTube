"""The mpv command line of the foreground video player."""

from __future__ import annotations

from collections.abc import Callable

from src import plat
from src import player as player_mod

# Software decoding drains a battery. Linux skips `auto-safe`: its vulkan decode gave corrupt VP9 on NVIDIA.
# mpv cannot exclude one decoder, so this lists the others (see the docs/code mirror).
_HWDEC_LINUX = "vaapi,nvdec,vdpau"
_HWDEC_OTHER = "auto-safe"


def build_command(
    exe: str,
    *,
    input_conf: str,
    socket_path: str,
    title: str,
    urls: list[str] | None,
    page_url: str,
    fmt: str,
    start: float | None = None,
    format_sort: list[str] | None = None,
) -> list[str]:
    """Play the resolved ``urls`` (video, or video and audio) directly; without them mpv resolves ``page_url``."""
    cmd = [
        exe,
        f"--input-conf={input_conf}",
        f"--input-ipc-server={socket_path}",
        "--no-terminal",
        "--really-quiet",
        "--msg-level=all=no",
        "--cache=yes",
        f"--hwdec={_HWDEC_LINUX if plat.IS_LINUX else _HWDEC_OTHER}",
        "--demuxer-max-bytes=150M",
        *player_mod.log_args(player_mod.debug_log_path("mpv-video")),
        *player_mod.start_args(start),
    ]
    if title:
        cmd += [f"--title={title}", f"--force-media-title={title}"]
    if urls:
        cmd += ["--no-ytdl", *player_mod.source_args(urls[0])]
        if len(urls) == 2:
            cmd.append(f"--audio-file={urls[1]}")
        return cmd + ["--", urls[0]]
    cmd.append(f"--ytdl-format={fmt}")
    if format_sort:  # -append takes one value whole; the plain option would split it at the commas
        cmd.append(f"--ytdl-raw-options-append=format-sort={','.join(format_sort)}")
    return cmd + ["--", page_url]


class VideoCommand:
    """The command for each launch attempt: a retry asks ``refresh`` for new URLs and keeps the old ones without."""

    def __init__(
        self,
        build: Callable[[list[str] | None], list[str]],
        urls: list[str] | None,
        refresh: Callable[[], list[str] | None] | None,
    ) -> None:
        self._build = build
        self._urls = urls
        self._refresh = refresh

    def __call__(self, attempt: int) -> list[str]:
        if attempt > 1 and self._refresh:
            self._urls = self._refresh() or self._urls
        return self._build(self._urls)
