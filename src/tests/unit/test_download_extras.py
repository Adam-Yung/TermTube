"""What a download keeps beside and inside the file, and how older downloads are brought up to it."""

import json

import pytest
from PIL import Image
from yt_dlp.postprocessor import EmbedThumbnailPP, FFmpegMetadataPP

from src import library
from src.downloads import EmbedPP, download_audio_with_progress, download_video_with_progress
from src.tests.fakes import download_config, downloading_with, mock_ydl

VID = "abc123def45"
LONG = "line one\n" + "x" * 900


@pytest.fixture(autouse=True)
def fresh_cache():
    library.invalidate_cache()
    yield
    library.invalidate_cache()


@pytest.mark.parametrize("download", [download_video_with_progress, download_audio_with_progress])
def test_a_download_saves_the_description_and_embeds_tags_and_art(tmp_path, download):
    with downloading_with(mock_ydl()) as built:
        download(VID, download_config(tmp_path))
    assert built.opts["writedescription"] and built.opts["writethumbnail"]
    added = [call.args[0] for call in built.ydl.add_post_processor.call_args_list]
    assert [(step.step, step.options) for step in added if isinstance(step, EmbedPP)] == [
        (FFmpegMetadataPP, {"add_metadata": True, "add_chapters": False}),
        (EmbedThumbnailPP, {"already_have_thumbnail": True}),
    ]


def test_a_failed_description_write_leaves_nothing_and_is_tried_again(tmp_path):
    audio = tmp_path / "a"
    _old_download(audio, description="bad \ud800 text")
    library.all_entries(tmp_path / "v", audio)
    assert not (audio / "song.description").exists()
    (audio / "song.info.json").write_text(json.dumps({"id": VID, "title": "song", "description": "ok"}),
                                          encoding="utf-8")
    library.invalidate_cache()
    library.all_entries(tmp_path / "v", audio)
    assert (audio / "song.description").read_text(encoding="utf-8") == "ok"


def _old_download(root, description=LONG):
    root.mkdir(parents=True, exist_ok=True)
    (root / "song.mp3").write_bytes(b"x")
    sidecar = {"id": VID, "title": "song", "description": description}
    (root / "song.info.json").write_text(json.dumps(sidecar), encoding="utf-8")
    Image.new("RGB", (4, 4), (255, 0, 0)).save(root / "song.webp", "WEBP")


def test_an_older_download_gets_its_jpeg_and_description(tmp_path):
    audio = tmp_path / "a"
    _old_download(audio)
    [entry] = library.all_entries(tmp_path / "v", audio)
    assert entry["_thumb_path"] == str(audio / "song.jpg") and not (audio / "song.webp").exists()
    assert (audio / "song.description").read_text(encoding="utf-8") == LONG
    assert (audio / "song.mp3").read_bytes() == b"x", "media is never rewritten"


def test_a_filled_in_download_is_not_touched_again(tmp_path):
    audio = tmp_path / "a"
    _old_download(audio)
    library.all_entries(tmp_path / "v", audio)
    (audio / "song.description").unlink()
    library.invalidate_cache()
    library.all_entries(tmp_path / "v", audio)
    assert not (audio / "song.description").exists()


def test_a_description_already_on_disk_is_kept(tmp_path):
    audio = tmp_path / "a"
    _old_download(audio)
    (audio / "song.description").write_text("mine", encoding="utf-8")
    library.all_entries(tmp_path / "v", audio)
    assert (audio / "song.description").read_text(encoding="utf-8") == "mine"


def test_delete_removes_the_description_too(tmp_path):
    audio = tmp_path / "a"
    _old_download(audio)
    [entry] = library.all_entries(tmp_path / "v", audio)
    result = library.safe_delete(entry, [audio], "audio")
    assert not result.failed and list(audio.iterdir()) == []
