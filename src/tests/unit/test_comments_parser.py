import json
from pathlib import Path

import pytest

from src import innertube, innertube_comments
from src.errors import RateLimited
from src.innertube_comments import Comments, CommentStore, comments_page, comments_token

_FIXTURE = Path(__file__).parent.parent / "fixtures" / "innertube_comments.json"
REPLIES = json.loads(_FIXTURE.read_text(encoding="utf-8"))


def test_the_token_is_found_and_off_differs_from_unknown():
    assert comments_token(REPLIES["watch"]) == "TOKEN"
    assert comments_token(REPLIES["watch_off"]) == ""
    assert comments_token({"contents": {}}) is None


def test_comments_come_in_order_with_their_words():
    state, items, _ = comments_page(REPLIES["page"])
    assert state == "ok" and [c.author for c in items] == ["@harborfan", "@quiet_reader", "@nightowl"]
    first, _, last = items
    assert (first.age, first.likes, first.pinned) == ("2 weeks ago", "1.2K", True)
    assert first.text.endswith("Watched it twice.") and last.likes == ""


def test_an_unknown_shape_is_an_error_and_no_threads_is_none():
    assert comments_page({}).state == "error"
    assert comments_page({"onResponseReceivedEndpoints": []}) == Comments("ok")
    assert comments_page({**REPLIES["page"], "frameworkUpdates": {}}).state == "error"


@pytest.mark.parametrize(("watch", "state"), [("watch", "ok"), ("watch_off", "off")])
def test_fetching_asks_twice_only_when_there_are_comments(monkeypatch, watch, state):
    asked: list[dict] = []
    monkeypatch.setattr(innertube, "_post_once", lambda url, payload, timeout: asked.append(payload) or (
        REPLIES["page" if "continuation" in payload else watch]))
    assert innertube_comments.fetch_comments("abcdefghijk").state == state
    assert len(asked) == (2 if state == "ok" else 1)


def test_a_rate_limit_is_not_retried(monkeypatch):
    asked = []
    monkeypatch.setattr(innertube, "_request", lambda *a, **k: asked.append(1) or (429, b""))
    with pytest.raises(RateLimited):
        innertube_comments.fetch_comments("abcdefghijk")
    assert len(asked) == 1


def test_the_store_forgets_the_oldest_and_stops_when_blocked():
    store = CommentStore()
    for n in range(101):
        store.put(str(n), Comments("ok"))
    assert store.get("0") is None and store.get("100") == Comments("ok")
    store.blocked = True
    assert store.get("0").state == "error"


def test_the_next_page_is_the_lists_own_token_not_a_replys():
    assert comments_page(REPLIES["page"]).more == "NEXT"
    last = comments_page(REPLIES["last_page"])
    assert last.state == "ok" and len(last.items) == 3 and last.more == ""


def test_a_later_page_is_one_request(monkeypatch):
    asked: list[dict] = []
    monkeypatch.setattr(innertube, "_post_once", lambda url, payload, timeout: asked.append(payload)
                        or REPLIES["last_page"])
    assert len(innertube_comments.fetch_more("NEXT").items) == 3
    assert [payload["continuation"] for payload in asked] == ["NEXT"]
