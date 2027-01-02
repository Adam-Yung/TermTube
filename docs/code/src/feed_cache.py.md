# src/feed_cache.py

The rules for cached id lists behind feeds and searches, split from `src/ytdlp.py`, its only caller. A cached list is served only when
enough of it is usable; a search extension is appended to the ids already stored, and nothing is stored when there is no list to append to.

Reviewed: 463f2a69 Runtime values moved to src/tuning.py. The defaults and calling sequence are unchanged.
