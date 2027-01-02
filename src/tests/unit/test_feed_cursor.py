"""FeedCursor advances one lazy listing in steps: no re-read, cancellable, typed errors."""

import pytest
import yt_dlp

from src import ytdlp
from src.errors import RateLimited
from src.feed_cursor import FeedCursor

FEED = [{"id": f"vid{n:08d}", "title": f"Video {n}"} for n in range(50)]


class _FakeYDL:
    """Records how the listing is opened and how far it was read."""

    opened: list[dict] = []
    reads = 0
    fail_at: int | None = None
    exits = 0
    sticky = False

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        _FakeYDL.exits += 1
        return False

    def extract_info(self, url, download=False, *, process=True):
        _FakeYDL.opened.append(self.opts)
        return {"entries": self._rows()}

    def _rows(self):
        for n, row in enumerate(FEED):
            if _FakeYDL.fail_at == n:
                _FakeYDL.fail_at = _FakeYDL.fail_at if _FakeYDL.sticky else None
                raise yt_dlp.utils.DownloadError("HTTP Error 429: Too Many Requests")
            _FakeYDL.reads += 1
            yield dict(row)


@pytest.fixture
def fake_ydl(monkeypatch):
    _FakeYDL.opened, _FakeYDL.reads, _FakeYDL.fail_at, _FakeYDL.exits = [], 0, None, 0
    _FakeYDL.sticky = False
    monkeypatch.setattr(ytdlp, "_make_ydl", lambda opts, config, auth=False: _FakeYDL(opts))
    monkeypatch.setattr(ytdlp, "_RETRY_DELAY_S", 0)
    return _FakeYDL


def test_batches_continue_without_rereading_the_top(fake_ydl, temp_cache):
    cur = FeedCursor("u", None, temp_cache)
    first = cur.take(20, set())
    second = cur.take(20, set())
    assert [e["id"] for e in first + second] == [e["id"] for e in FEED[:40]]
    assert len(fake_ydl.opened) == 1
    assert fake_ydl.reads == 40


def test_skipped_ids_are_consumed_but_not_returned(fake_ydl, temp_cache):
    cur = FeedCursor("u", None, temp_cache)
    got = cur.take(10, {e["id"] for e in FEED[:5]})
    assert [e["id"] for e in got] == [e["id"] for e in FEED[5:15]]


def test_exhausted_feed_stops_asking(fake_ydl, temp_cache):
    cur = FeedCursor("u", None, temp_cache)
    assert len(cur.take(80, set())) == 50
    assert cur.exhausted
    assert cur.take(80, set()) == []
    assert len(fake_ydl.opened) == 1


def test_close_during_a_take_stops_it_and_closes_the_extractor_once(fake_ydl, temp_cache):
    cur = FeedCursor("u", None, temp_cache)
    got = cur.take(30, set(), on_first_batch=lambda rows: cur.close(), first_batch_size=5)
    assert len(got) == 5
    assert cur.closed and fake_ydl.exits == 1
    assert cur.take(10, set()) == []


def test_cancel_all_stops_the_cursor(fake_ydl, temp_cache):
    cur = FeedCursor("u", None, temp_cache)
    cur.take(5, set())
    ytdlp.cancel_all()
    assert cur.closed and cur.take(5, set()) == []


def test_a_failure_before_any_row_raises_a_typed_error(fake_ydl, temp_cache):
    fake_ydl.fail_at, fake_ydl.sticky = 0, True
    cur = FeedCursor("u", None, temp_cache)
    with pytest.raises(RateLimited):
        cur.take(5, set())


def test_a_failed_feed_is_not_cached(fake_ydl, temp_cache):
    fake_ydl.fail_at, fake_ydl.sticky = 0, True
    with pytest.raises(RateLimited):
        ytdlp.fetch_page_batch("u", None, temp_cache, feed_key="home", cursor=FeedCursor("u", None, temp_cache))
    assert temp_cache.get_feed("home") is None


def test_a_failure_after_rows_keeps_them_and_the_next_take_reopens(fake_ydl, temp_cache):
    fake_ydl.fail_at = 7
    cur = FeedCursor("u", None, temp_cache)
    got = cur.take(20, set())
    assert len(got) == 7
    again = cur.take(20, {e["id"] for e in got})
    assert [e["id"] for e in again][:3] == [e["id"] for e in FEED[7:10]]
    assert len(fake_ydl.opened) == 2


MIXED = [
    {"id": "vid00000001", "title": "A video"},
    {"id": "RDdQw4w9WgXcQ", "ie_key": "YoutubeTab", "url": "https://www.youtube.com/playlist?list=RDdQw4w9WgXcQ",
     "title": "Mix - Rick", "channel": "YouTube", "thumbnails": [{"url": "https://i.ytimg.com/vi/x/hq.jpg"}]},
    {"id": "UCabc", "ie_key": "YoutubeTab", "url": "https://www.youtube.com/channel/UCabc", "title": "A channel"},
    {"id": "PLhits", "ie_key": "YoutubeTab", "url": "https://www.youtube.com/playlist?list=PLhits", "title": "Hits"},
]


def test_home_keeps_playlist_and_mix_rows_and_the_other_feeds_do_not(fake_ydl, temp_cache, monkeypatch):
    monkeypatch.setattr(_FakeYDL, "_rows", lambda self: iter([dict(r) for r in MIXED]))
    home = FeedCursor("u", None, temp_cache, playlists=True).take(10, set())
    assert [e["id"] for e in home] == ["vid00000001", "RDdQw4w9WgXcQ", "PLhits"]
    mix = home[1]
    assert mix["_is_playlist"] and mix["url"].endswith("list=RDdQw4w9WgXcQ") and mix["_playlist_name"] == "Mix - Rick"
    assert mix["thumbnail"] == "https://i.ytimg.com/vi/x/hq.jpg"
    other = FeedCursor("u", None, temp_cache).take(10, set())
    assert [e["id"] for e in other] == ["vid00000001"]


def _listing_rows(reads):
    for row in FEED:
        reads.append(row["id"])
        yield dict(row, _type="url", ie_key="Youtube", timestamp=1735689600,
                   url=f"https://www.youtube.com/watch?v={row['id']}")


def test_home_first_paint_does_not_drain_yt_dlp(monkeypatch, temp_cache):
    from yt_dlp.extractor.youtube import YoutubeTabIE

    reads = []
    paints = []

    monkeypatch.setattr(YoutubeTabIE, "extract", lambda self, url: {
        "_type": "playlist", "id": "home", "entries": _listing_rows(reads),
    })
    cur = FeedCursor(ytdlp.FEED_URLS["home"], None, temp_cache, playlists=True)
    try:
        entries = cur.take(20, set(), on_first_batch=lambda batch: paints.append(len(reads)))
        assert paints == [15]
        assert len(reads) == 20
        assert entries[0]["upload_date"] == "20250101"
    finally:
        cur.close()


def test_new_listing_preserves_fresh_video_details(fake_ydl, temp_cache):
    vid = FEED[0]["id"]
    temp_cache.put_video({"id": vid, "_innertube": True, "description": "Full", "view_count": 123,
                          "upload_date": "20260101", "watched_at": 42})
    before = temp_cache.get_video(vid)
    row = FeedCursor("u", None, temp_cache).take(1, set())[0]
    assert row["description"] == "Full" and row["view_count"] == 123 and row["upload_date"] == "20260101"
    assert row["_innertube"] and "watched_at" not in row
    assert temp_cache.get_video(vid)["_cached_at"] == before["_cached_at"]
    temp_cache.put_feed("home", [vid])
    again = ytdlp.feed_cache.cached_entries(temp_cache, "home", set(), 1, minimum=1)
    assert again[0]["title"] == row["title"]
    assert "watched_at" not in again[0]


def test_empty_listing_ends_without_retry_and_releases_extractor(fake_ydl, temp_cache, monkeypatch):
    monkeypatch.setattr(_FakeYDL, "_rows", lambda self: iter(()))
    cur = FeedCursor("u", None, temp_cache)
    assert cur.take(5, set()) == []
    assert len(fake_ydl.opened) == 1
    assert cur.exhausted and fake_ydl.exits == 1
    cur.close()
    assert fake_ydl.exits == 1


def test_rate_limit_does_not_retry_the_listing(fake_ydl, temp_cache):
    fake_ydl.fail_at = 0
    cur = FeedCursor("u", None, temp_cache)
    with pytest.raises(RateLimited):
        cur.take(5, set())
    assert len(fake_ydl.opened) == 1


def test_cancelling_in_retry_wait_keeps_the_extractor_closed(fake_ydl, temp_cache, monkeypatch):
    from unittest.mock import Mock

    monkeypatch.setattr(fake_ydl, "_rows", Mock(side_effect=yt_dlp.utils.DownloadError("connection reset")))
    cur = FeedCursor("u", None, temp_cache)
    monkeypatch.setattr(cur._cancel, "wait", lambda delay: cur.close() or True)
    assert cur.take(1, set()) == []
    assert len(fake_ydl.opened) == fake_ydl.exits == 1
