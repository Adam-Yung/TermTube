"""A video's top comments: the two ``/next`` requests, their parsers, and what was read this session."""

from __future__ import annotations

from collections import OrderedDict
from typing import NamedTuple

from src import innertube
from src.local_files import is_local_id

_SECTION = "comment-item-section"
_KEPT = 100


class Comment(NamedTuple):
    author: str
    age: str
    likes: str
    text: str
    pinned: bool = False


class Comments(NamedTuple):
    """``state`` is ``ok`` (``items`` may be empty), ``off`` (turned off for the video) or ``error``.

    ``more`` asks for the next page; empty after the last.
    """

    state: str
    items: tuple[Comment, ...] = ()
    more: str = ""


FAILED = Comments("error")


class CommentStore:
    """The last videos' comments, in memory only. ``blocked``: YouTube said to stop asking.

    ``loading`` holds the videos whose next page is being read.
    """

    def __init__(self) -> None:
        self._kept: OrderedDict[str, Comments] = OrderedDict()
        self.blocked = False
        self.loading: set[str] = set()

    def get(self, video_id: str) -> Comments | None:
        return self._kept.get(video_id) or (FAILED if self.blocked else None)

    def put(self, video_id: str, comments: Comments) -> None:
        self._kept[video_id] = comments
        self._kept.move_to_end(video_id)
        while len(self._kept) > _KEPT:
            self._kept.popitem(last=False)


def _find(node: object, key: str):
    """Every value stored under ``key``, anywhere in a reply."""
    if isinstance(node, dict):
        if key in node:
            yield node[key]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from _find(child, key)


def comments_token(reply: dict) -> str | None:
    """The token for the comments, ``""`` when they are turned off, None when the reply has no comment section."""
    for section in _find(reply, "itemSectionRenderer"):
        if section.get("sectionIdentifier") == _SECTION:
            return next((c["token"] for c in _find(section, "continuationCommand") if c.get("token")), "")
    return None


def _comment(payload: dict, pinned: bool) -> Comment:
    properties, toolbar = payload.get("properties", {}), payload.get("toolbar", {})
    return Comment(
        author=payload.get("author", {}).get("displayName", ""),
        age=properties.get("publishedTime", ""),
        likes=toolbar.get("likeCountNotliked", "").strip(),
        text=properties.get("content", {}).get("content", ""),
        pinned=pinned,
    )


def _next_page(reply: dict) -> str:
    """The token at the end of the list of threads. A thread's replies have their own, which lie deeper."""
    for items in _find(reply.get("onResponseReceivedEndpoints", []), "continuationItems"):
        for item in items:
            endpoint = item.get("continuationItemRenderer", {}).get("continuationEndpoint", {})
            if token := endpoint.get("continuationCommand", {}).get("token"):
                return token
    return ""


def comments_page(reply: dict) -> Comments:
    """The threads of a comments reply, in YouTube's order. The words sit apart from the threads, joined by key."""
    if "onResponseReceivedEndpoints" not in reply:
        return FAILED
    payloads = {p.get("key"): p for p in _find(reply.get("frameworkUpdates", {}), "commentEntityPayload")}
    views = [thread.get("commentViewModel", {}).get("commentViewModel", {})
             for thread in _find(reply["onResponseReceivedEndpoints"], "commentThreadRenderer")]
    found = tuple(_comment(payloads[v["commentKey"]], bool(v.get("pinnedText")))
                  for v in views if v.get("commentKey") in payloads)
    if views and not found:
        return FAILED
    return Comments("ok", found, _next_page(reply))


def fetch_comments(video_id: str) -> Comments:
    """One request for the token, one for the threads. Anonymous.

    Never retried: a 429 raises ``RateLimited`` and a dead connection ``NetworkDown``.
    """
    if is_local_id(video_id):
        return FAILED
    first = innertube._post_once(innertube._NEXT_URL, {"videoId": video_id, "context": innertube._WEB_CONTEXT}, 8)
    token = comments_token(first) if first else None
    if not token:
        return FAILED if token is None else Comments("off")
    return fetch_more(token)


def fetch_more(token: str) -> Comments:
    """The page of threads that ``token`` names. One request, on the same terms as ``fetch_comments``."""
    reply = innertube._post_once(innertube._NEXT_URL, {"continuation": token, "context": innertube._WEB_CONTEXT}, 8)
    return comments_page(reply) if reply else FAILED
