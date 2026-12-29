# src/innertube_comments.py

A video's top comments for the Modern look's Comments frame. Anonymous: it posts through `innertube._post_once`, so no cookies are sent.

- Two `/next` requests. The first (`videoId`) names the comment section; its `continuationCommand` token is absent when comments are
  off (a `messageRenderer` stands there instead). A reply with no comment section at all is an error, not "off".
- The second (`continuation`) returns threads that hold only a `commentKey`. The words are apart, in
  `frameworkUpdates…mutations[].payload.commentEntityPayload`, joined by that key. Recorded 2026-12-27 into
  `src/tests/fixtures/innertube_comments.json`, with invented words and names.
- Not retried, unlike `_post_json`: comments are optional, and a 429 must end the asking for the session (`CommentStore.blocked`).
- The store is in memory only (last 100 videos), so incognito leaves nothing behind. Failures are not stored: resting on the video
  again asks again.

Tests: `src/tests/unit/test_comments_parser.py`. No yt-dlp fallback. Not covered by the weekly canary.

Later pages (`fetch_more`) are one `/next` request each, on the token at the end of the list of threads (`continuationItemRenderer`
directly in `continuationItems`). Each thread's replies have a token of the same kind deeper down, which is not the list's. Page one
arrives as `reloadContinuationItemsCommand`, later ones as `appendContinuationItemsAction`, 20 threads a page (checked live 2026-12-28;
the last page has no token).
