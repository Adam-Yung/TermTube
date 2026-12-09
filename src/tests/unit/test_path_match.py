"""Fuzzy path matching for the Local search: subsequences, ranking, tokens, accents, narrowing."""

import time

import pytest

from src.path_match import PathIndex


def index(*paths):
    idx = PathIndex()
    idx.extend(list(paths))
    return idx


def top(idx, query, limit=10):
    return [idx.paths[h.index] for h in idx.rank(query, limit).hits]


def test_matches_a_subsequence_case_insensitively_and_skips_the_rest():
    idx = index("Music/Rock/Alpha.mp3", "beta.mkv", "notes")
    assert top(idx, "rka") == ["Music/Rock/Alpha.mp3"]
    assert top(idx, "BETA") == ["beta.mkv"]
    assert top(idx, "zzz") == []


def test_file_name_prefix_beats_a_spread_match_and_a_deeper_one():
    idx = index("deep/er/a_l_p.mp3", "music/alpine.mp3", "alpha.mp3")
    assert top(idx, "alp") == ["alpha.mp3", "music/alpine.mp3", "deep/er/a_l_p.mp3"]


def test_a_match_inside_the_file_name_beats_one_spread_over_the_folders():
    idx = index("a/b/c/xyz.mp3", "abc/other.mp3")
    assert top(idx, "abc") == ["abc/other.mp3", "a/b/c/xyz.mp3"]


def test_every_space_separated_token_must_match():
    idx = index("rock/beat.mp3", "rock/song.mp3", "pop/beat.mp3")
    assert top(idx, "rock beat") == ["rock/beat.mp3"]


def test_accents_fold_both_ways():
    idx = index("Café/song.mp3", "cafe/other.mp3")
    assert sorted(top(idx, "cafe")) == ["Café/song.mp3", "cafe/other.mp3"]
    assert sorted(top(idx, "café")) == ["Café/song.mp3", "cafe/other.mp3"]


def test_positions_point_at_the_matched_letters_of_the_original_path():
    idx = index("Music/Alpha.mp3")
    hit = idx.rank("mal", 5).hits[0]
    assert "".join(idx.paths[0][i] for i in hit.positions).lower() == "mal"


def test_positions_are_empty_when_folding_changes_the_length():
    idx = index("ﬁsh/ﬁle.mp3")
    hit = idx.rank("fsh", 5).hits[0]
    assert hit.positions == ()


def test_empty_query_lists_the_first_rows_in_walk_order():
    idx = index("a", "b", "c")
    result = idx.rank("  ", 2)
    assert [h.index for h in result.hits] == [0, 1] and result.matched == [0, 1, 2]


def test_narrowing_to_the_previous_matches_gives_the_same_answer_as_a_full_search():
    idx = index("alpha/one.mp3", "alps/two.mp3", "beta/alp.mp3", "gamma/zzz.mp3")
    first = idx.rank("al", 10)
    assert idx.rank("alp", 10, within=first.matched).matched == idx.rank("alp", 10).matched


def test_upto_ranks_only_the_rows_that_existed_then():
    idx = index("one.mp3", "two.mp3")
    assert idx.rank("mp3", 10, upto=1).matched == [0]


def test_rows_added_after_a_search_are_found_by_the_next_one():
    idx = index("one.mp3")
    assert top(idx, "two") == []
    idx.extend(["two.mp3"])
    assert top(idx, "two") == ["two.mp3"]


@pytest.mark.timing
def test_twenty_thousand_paths_rank_quickly():
    idx = PathIndex()
    idx.extend([f"library/artist{i % 300}/album{i % 40}/track {i:05d} song.mp3" for i in range(20_000)])
    start = time.perf_counter()
    idx.rank("trk song", 8)
    assert time.perf_counter() - start < 0.1
