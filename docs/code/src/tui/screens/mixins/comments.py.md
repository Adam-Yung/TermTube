# src/tui/screens/mixins/comments.py

`CommentsMixin`, a base of `DetailFocusMixin`. `CardInfo` posts `CommentsWanted` when its Comments frame shows a video whose comments
are not known; the mixin waits `COMMENTS_DWELL_S` (0.6 s, longer than a key repeat) and reads them in the `comments` worker group.
`_cancel_pending_focus_and_thumb` stops the timer. The result reaches the panel only while it still shows that video, and a panel that a look change removed is left alone.
If another screen's request answered during the dwell, the panel is repainted from the store instead of asking again.
Because the frame asks, a narrow window never asks, and a window made wide asks without a cursor move.

The next page is asked for when the reader scrolls near the end of the Comments frame (`InfoBox.NearEnd`, then
`CardInfo.MoreCommentsWanted`), in the `more-comments` group: one request at a time over all videos (`CommentStore.loading`), appended to
what the store holds, so it is there when the cursor comes back. A failure is written under the list and not retried until then; a 429
blocks the store for the session.

Reviewed: 5de920bd Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
