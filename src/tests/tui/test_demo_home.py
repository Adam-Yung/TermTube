"""The demo stage's fakes drive the real Home tab: the fictional feed shows, and nothing reaches the network."""


from src.tests.fakes import demo_module
from src.tests.tui.waits import settle, until
from src.tui.widgets.video_list import VideoListPanel

catalog = demo_module("catalog")
fakes = demo_module("fakes")


async def test_home_shows_the_fictional_feed(quiet_app, monkeypatch, tmp_path):
    videos = catalog.videos()
    fakes.install(videos, tmp_path, put=monkeypatch.setattr)
    async with quiet_app.run_test(size=(120, 40)) as pilot:
        panel = quiet_app.screen.query_one(VideoListPanel)
        await until(pilot, lambda: panel.visited_entries())
        await settle(quiet_app, pilot)
        assert panel.visited_entries()[0]["title"] == videos[0]["title"]
