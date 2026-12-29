from __future__ import annotations

from textual import work
from textual.timer import Timer

from src import innertube_comments, logger
from src.errors import RateLimited
from src.innertube_comments import FAILED, Comments
from src.tui.widgets.card_info import CardInfo

COMMENTS_DWELL_S = 0.6  # two requests each: asked only for a video the cursor rests on


class CommentsMixin:
    """Reads the comments the information frames ask for. The screen sets ``_comments_timer`` and has ``_detail``."""

    _comments_timer: Timer | None

    def on_card_info_comments_wanted(self, message: CardInfo.CommentsWanted) -> None:
        self._cancel_comments()
        vid = message.video_id
        self._comments_timer = self.set_timer(COMMENTS_DWELL_S, lambda: self._kick_comments(vid))

    def on_card_info_more_comments_wanted(self, message: CardInfo.MoreCommentsWanted) -> None:
        """One request at a time for a video, and none once YouTube has said to stop."""
        vid, store, detail = message.video_id, self.app.comments, self._detail()
        known = store.get(vid)
        if vid in store.loading or not known or not known.more:
            return
        if store.blocked:
            detail.more_comments_failed(vid)
            return
        store.loading.add(vid)
        detail.refresh_comments(vid, known)
        self._more_comments_worker(vid, known, detail)

    def _cancel_comments(self) -> None:
        if self._comments_timer is not None:
            self._comments_timer.stop()
            self._comments_timer = None

    def _kick_comments(self, vid: str) -> None:
        self._comments_timer = None
        detail, store = self._detail(), self.app.comments
        if detail.current_id != vid or not detail.query_one("#card-comments").display:
            return
        known = store.get(vid)
        if known is None:
            self._comments_worker(vid, detail)
        else:  # another screen's request answered while this one waited
            detail.refresh_comments(vid, known)

    @work(thread=True, exclusive=True, group="comments")
    def _comments_worker(self, vid: str, detail: CardInfo) -> None:
        store = self.app.comments
        try:
            comments = innertube_comments.fetch_comments(vid)
        except RateLimited:
            store.blocked, comments = True, FAILED
        except Exception as exc:
            logger.debug("comments %s: %s", vid, exc)
            comments = FAILED
        if comments is not FAILED:  # a failure is asked again when the cursor comes back
            store.put(vid, comments)
        self.app.call_from_thread(detail.refresh_comments, vid, comments)

    @work(thread=True, group="more-comments")
    def _more_comments_worker(self, vid: str, known: Comments, detail: CardInfo) -> None:
        store = self.app.comments
        try:
            page = innertube_comments.fetch_more(known.more)
        except RateLimited:
            store.blocked, page = True, FAILED
        except Exception as exc:
            logger.debug("more comments %s: %s", vid, exc)
            page = FAILED
        finally:
            store.loading.discard(vid)
        if page.state != "ok":
            self.app.call_from_thread(detail.more_comments_failed, vid)
            return
        merged = Comments("ok", known.items + page.items, page.more)
        store.put(vid, merged)
        self.app.call_from_thread(detail.refresh_comments, vid, merged)
