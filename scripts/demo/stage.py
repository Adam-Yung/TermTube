#!/usr/bin/env python3
"""The real TermTube on a fictional YouTube with no network: the stage for the demo recordings.

Usage: .venv/bin/python scripts/demo/stage.py [--workdir DIR] [--theme NAME]   (macOS and Linux; details in the mirror)
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import tempfile
from functools import partial
from pathlib import Path

import catalog  # this folder is on the path because Python runs this file as a script
import fakes
import pixelart

ROOT = Path(__file__).resolve().parents[2]

VIDEO_SIZE = 240 * 1024 * 1024  # a downloaded video's apparent size; the file is sparse
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", None}


def prepare(tmp: Path, theme: str) -> Path:
    """Private directories and config; the environment is set before ``src`` is imported, which reads it at import."""
    dirs = {name: tmp / name for name in ("cfg", "cache", "run", "audio", "video", "mpv", "streams")}
    for path in dirs.values():
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    # ytdl=no: should a fake ever hand mpv a youtube.com URL, mpv refuses it rather than fetch it past the guard
    (dirs["mpv"] / "mpv.conf").write_text("ao=null\nytdl=no\n", encoding="utf-8")
    os.environ.update(XDG_CONFIG_HOME=str(dirs["cfg"]), XDG_RUNTIME_DIR=str(dirs["run"]),
                      TERMTUBE_CACHE_DIR=str(dirs["cache"]), MPV_HOME=str(dirs["mpv"]))
    import yaml

    config = tmp / "config.yaml"
    config.write_text(yaml.safe_dump({
        "browser": "none", "cookie_prewarm": False, "theme": theme, "thumbnail_format": "symbols",
        "thumbnail_warning_dismissed": True, "video_dir": str(dirs["video"]), "audio_dir": str(dirs["audio"]),
        "sponsorblock": {"enabled": True, "auto_skip": False, "categories": ["sponsor", "selfpromo"]},
    }), encoding="utf-8")
    return config


def _sidecar(video: dict) -> dict:
    keys = ("id", "title", "uploader", "channel", "channel_id", "duration", "view_count", "upload_date", "description")
    return {k: video[k] for k in keys}


def seed_library(tmp: Path, videos: list[dict]) -> None:
    for index, kind in catalog.library():
        video = videos[index]
        stem = tmp / kind / f"{video['title']}_{video['uploader']}"
        if kind == "audio":
            fakes.write_silence(stem.with_suffix(".wav"), video["duration"])
        else:
            with open(stem.with_suffix(".mp4"), "wb") as media:
                media.truncate(VIDEO_SIZE)
        stem.with_name(stem.name + ".info.json").write_text(json.dumps(_sidecar(video)), encoding="utf-8")
        pixelart.write(video["_scene"], video["id"], stem.with_suffix(".jpg"))


def seed_thumbnails(videos: list[dict]) -> None:
    from src.cache import THUMB_DIR

    for video in videos:
        pixelart.write(video["_scene"], video["id"], THUMB_DIR / f"{video['id']}.jpg")
    for avatar_id, scene in catalog.avatar_ids().items():
        pixelart.write(scene, avatar_id, THUMB_DIR / f"{avatar_id}.jpg", square=True)


def seed_stores(videos: list[dict]) -> None:
    from src import history, playlist, search_history, store

    history.HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    history.HISTORY_PATH.write_text(json.dumps({"version": 2, "data": catalog.history()}), encoding="utf-8")
    for name, picks in catalog.playlists():
        playlist.create(name, [videos[i] for i in picks])
    for query in reversed(catalog.SEARCH_HISTORY):
        search_history.add(query)
    store.flush_all()


def _local_only(resolve, host, *args, **kwargs):
    if host not in _LOCAL_HOSTS:
        raise socket.gaierror(f"the demo stage does not use the network (tried {host})")
    return resolve(host, *args, **kwargs)


def guard_network() -> None:
    """Refuse every host but this machine, and any proxy: what the fakes missed fails as if offline."""
    os.environ["no_proxy"] = "*"
    socket.getaddrinfo = partial(_local_only, socket.getaddrinfo)


def run(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run TermTube on fictional data with no network.")
    parser.add_argument("--workdir", type=Path, help="where the private config and cache go (default: a new temp dir)")
    parser.add_argument("--theme", default="crimson", help="crimson | amber | ocean | midnight")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT))  # ``src``; imported only after prepare() has set the environment it reads
    if args.workdir:
        _start(args.workdir, args.theme)
        return
    with tempfile.TemporaryDirectory(prefix="termtube-demo-") as tmp:
        _start(Path(tmp), args.theme)


def check_private(tmp: Path) -> None:
    """Refuse to seed if any store resolved outside ``tmp``: ``src`` was imported before ``prepare`` set its paths."""
    from src import history, playlist, search_history
    from src.cache import THUMB_DIR

    paths = [history.HISTORY_PATH, playlist._PLAYLISTS_PATH, search_history.SEARCH_HISTORY_PATH, THUMB_DIR]
    outside = [str(p) for p in paths if not Path(p).resolve().is_relative_to(tmp.resolve())]
    if outside:
        raise SystemExit(f"demo stage: refusing to write outside {tmp}: {', '.join(outside)}")


def _start(tmp: Path, theme: str) -> None:
    config = prepare(tmp, theme)
    guard_network()
    check_private(tmp)
    videos = catalog.videos()
    seed_thumbnails(videos)
    seed_library(tmp, videos)
    seed_stores(videos)
    fakes.install(videos, tmp / "streams")
    os.chdir(tmp / "audio")  # the Local tab lists where TermTube started: the fictional downloads, not this checkout
    from src.main import main

    sys.argv = ["termtube", "--config", str(config)]
    main()


if __name__ == "__main__":
    run()
