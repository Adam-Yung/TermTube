import pytest

from src import channel_ref

ID = "UCuAXFkgsw1L7xaCfnd5JJOw"


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/channel/{ID}", f"https://www.youtube.com/channel/{ID}/videos?view=0",
        f"https://m.youtube.com/channel/{ID}/", f"  https://www.youtube.com/channel/{ID}  ",
    ],
)
def test_channel_id_reads_the_id_form(url):
    assert channel_ref.channel_id(url) == ID


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/@RickAstleyYT", "https://www.youtube.com/@RickAstleyYT/playlists",
        "https://www.youtube.com/c/Rick", "https://www.youtube.com/user/rickastley/videos",
        "", "not a url", "https://www.youtube.com/", "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/channel/UCshort", "https://www.youtube.com/playlist?list=PLx",
        "https://www.youtube.com/channelx/" + ID,
    ],
)
def test_channel_id_is_none_without_an_id_in_the_url(url):
    assert channel_ref.channel_id(url) is None


def test_is_channel_id():
    assert channel_ref.is_channel_id(ID)
    assert not channel_ref.is_channel_id("UCx") and not channel_ref.is_channel_id("")
