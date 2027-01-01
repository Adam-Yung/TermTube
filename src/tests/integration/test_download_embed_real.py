"""The embedding steps of a download, run with the real managed ffmpeg on files generated here."""

import subprocess

import pytest
import yt_dlp

from src import downloads, local_media

FFMPEG = local_media._tool("ffmpeg")
pytestmark = pytest.mark.skipif(not (FFMPEG and local_media._tool("ffprobe")), reason="managed ffmpeg is not installed")


def _make(path, *args):
    subprocess.run([FFMPEG, "-v", "error", "-y", *args, str(path)], check=True, timeout=60)


@pytest.mark.parametrize("ext", ["mp3", "mp4"])
def test_tags_and_cover_end_up_in_the_file(tmp_path, ext):
    media, art = tmp_path / f"song.{ext}", tmp_path / "song.webp"
    picture = [] if ext == "mp3" else ["-f", "lavfi", "-i", "testsrc=duration=1:size=160x120:rate=10"]
    _make(media, "-f", "lavfi", "-i", "sine=duration=1", *picture)
    _make(art, "-f", "lavfi", "-i", "color=red:size=64x64:duration=1", "-frames:v", "1")
    info = {"id": "x", "ext": ext, "filepath": str(media), "title": "A Title", "uploader": "Ada",
            "description": "About it", "thumbnails": [{"id": "0", "url": "unused", "filepath": str(art)}]}
    opts = {"quiet": True, "ffmpeg_location": str(FFMPEG), "postprocessors": downloads.embed_steps()}
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.post_process(str(media), info)
    probed = local_media._probe(str(media))
    tags = {k.lower(): v for k, v in probed["format"]["tags"].items()}
    assert (tags["title"], tags["artist"]) == ("A Title", "Ada") and "About it" in tags.values()
    assert any(local_media._is_cover(s) for s in probed["streams"])
    assert art.exists()
