"""Ordering constraints shared across workers."""

from src import tuning


def test_focus_requests_prioritize_video_details():
    assert 0 < tuning.FOCUS_DWELL_S < tuning.THUMB_DWELL_S < tuning.PREFETCH_DWELL_S < tuning.COMMENTS_DWELL_S


def test_home_shows_a_partial_batch_before_paging():
    assert 0 < tuning.FIRST_BATCH_COUNT < tuning.BATCH_FETCH_COUNT <= tuning.MAX_FEED_ENTRIES
    assert 0 < tuning.FEED_LEAD < tuning.BATCH_FETCH_COUNT


def test_quit_allows_child_cleanup_before_forced_exit():
    assert 0 < tuning.KILL_TIMEOUT_S < tuning.FORCE_EXIT_AFTER_S < tuning.GRACE_S
