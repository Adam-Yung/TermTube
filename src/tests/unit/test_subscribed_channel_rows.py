"""Subscribed-channel rows built from yt-dlp's flat listing."""
from src.flat_entries import subscribed_channel_row


def test_the_row_keeps_the_picture_yt_dlp_lists():
    row = subscribed_channel_row({
        "id": "UC" + "a" * 22, "title": "Channel",
        "thumbnails": [{"url": "//yt3.ggpht.com/a=s88-c"}, {"url": "//yt3.ggpht.com/a=s176-c"}],
    })

    assert row["thumbnail"] == "https://yt3.ggpht.com/a=s176-c"


def test_a_listing_without_a_picture_leaves_the_row_without_one():
    assert subscribed_channel_row({"id": "UC" + "a" * 22})["thumbnail"] == ""
