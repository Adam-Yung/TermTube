"""A channel header with an avatar loads it."""
from src.tui.screens.channel_screen import ChannelScreen


async def test_a_header_with_an_avatar_asks_for_it(app, monkeypatch):
    asked = []
    monkeypatch.setattr(ChannelScreen, "_load_channel_info", lambda self: None)
    monkeypatch.setattr(ChannelScreen, "_start_content_once", lambda self: None)
    monkeypatch.setattr(
        "src.tui.screens.mixins.channel_header.load_thumbnail",
        lambda _app, _panel, avatar_id, **kw: asked.append((avatar_id, kw["url"], kw["is_current"]())),
    )
    async with app.run_test(size=(110, 34)) as pilot:
        app.push_screen(ChannelScreen("https://www.youtube.com/channel/UCa", "A"))
        await pilot.pause()
        app.screen._apply_info({"channel": "A", "channel_id": "UCa", "thumbnail": "https://example.invalid/a.jpg"})
        await app.workers.wait_for_complete()
        assert asked == [("ch_UCa", "https://example.invalid/a.jpg", True)]


async def _avatar_request(app, monkeypatch, size):
    asked = []
    monkeypatch.setattr(ChannelScreen, "_load_channel_info", lambda self: None)
    monkeypatch.setattr(ChannelScreen, "_start_content_once", lambda self: None)
    monkeypatch.setattr(
        "src.tui.screens.mixins.channel_header.load_thumbnail",
        lambda _app, _panel, avatar_id, **kw: asked.append((kw.get("cols"), kw.get("rows"))),
    )
    async with app.run_test(size=size) as pilot:
        app.push_screen(ChannelScreen("https://www.youtube.com/channel/UCa", "A"))
        await pilot.pause()
        app.screen._apply_info({"channel": "A", "channel_id": "UCa", "thumbnail": "https://example.invalid/a.jpg"})
        await app.workers.wait_for_complete()
        (cols, rows), = asked
        return cols, rows, app.screen.query_one("#ch-thumbnail").size


async def test_the_half_block_avatar_fits_its_box_and_stays_square(app, monkeypatch):
    """A 38x20 default drawn into the narrow avatar box wrapped every row into stripes."""
    cols, rows, box = await _avatar_request(app, monkeypatch, (110, 34))
    assert cols <= box.width and rows <= box.height
    assert cols == rows * 2  # two pixel rows per cell: a square picture


async def test_a_column_narrower_than_the_box_is_tall_limits_the_avatar_by_width(app, monkeypatch):
    cols, rows, box = await _avatar_request(app, monkeypatch, (100, 40))
    assert box.width < box.height * 2  # the width is what limits here
    assert cols <= box.width and cols == rows * 2
