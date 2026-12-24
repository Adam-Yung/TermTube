"""Fuzzy matching of file paths for the Local search: every typed letter in order, ranked like fzf, no dependency."""

from __future__ import annotations

import heapq
import re
from dataclasses import dataclass

from src.fuzzy import fold

_BOUNDARY = "/_-. ()[]"
_GAP_PENALTY = 4.0
_IN_NAME = 40.0
_NAME_START = 30.0
_WORD_START = 15.0
_DEPTH_PENALTY = 2.0
_LENGTH_PENALTY = 0.05
_FLOOR = 10.0


@dataclass(frozen=True)
class Hit:
    index: int
    positions: tuple[int, ...]


@dataclass
class Result:
    hits: list[Hit]
    matched: list[int]


def _pattern(token: str) -> re.Pattern[str]:
    return re.compile(".*?".join(re.escape(c) for c in token), re.DOTALL)


def _token_score(rx: re.Pattern[str], token: str, folded: str, name_start: int) -> tuple[float, int] | None:
    """Score and start of the compact match of ``token`` in ``folded``, preferring one inside the file name."""
    match = rx.search(folded, name_start)
    in_name = match is not None
    if match is None:
        match = rx.search(folded)
        if match is None:
            return None
    start = match.start()
    score = max(100.0 - _GAP_PENALTY * (match.end() - start - len(token)), _FLOOR)
    if in_name:
        score += _IN_NAME
    if start == name_start:
        score += _NAME_START
    elif start == 0 or folded[start - 1] in _BOUNDARY:
        score += _WORD_START
    return score, start


def _score(patterns: list[tuple[str, re.Pattern[str]]], folded: str) -> tuple[float, list[int]] | None:
    """Total score of a path and where each token's match starts; None when a token is absent."""
    name_start = folded.rfind("/") + 1
    total = 0.0
    starts: list[int] = []
    for token, rx in patterns:
        found = _token_score(rx, token, folded, name_start)
        if found is None:
            return None
        total += found[0]
        starts.append(found[1])
    return total - _DEPTH_PENALTY * folded.count("/") - _LENGTH_PENALTY * len(folded), starts


def _positions(path: str, folded: str, tokens: list[str], starts: list[int]) -> tuple[int, ...]:
    """Indexes in ``path`` of the letters each token matched; none when folding moved the letters."""
    if len(path) != len(folded):
        return ()
    found: set[int] = set()
    for token, start in zip(tokens, starts, strict=True):
        at = start
        for char in token:
            at = folded.find(char, at)
            found.add(at)
            at += 1
    return tuple(sorted(found))


class PathIndex:
    """Paths plus their folded form, so a keystroke folds nothing. Append-only.

    ``extend`` may run on one thread while ``rank`` runs on another: the folded list grows before the path list,
    and ``rank`` reads its length from the path list.
    """

    def __init__(self) -> None:
        self.paths: list[str] = []
        self._folded: list[str] = []

    def extend(self, paths: list[str]) -> None:
        self._folded.extend(fold(p) for p in paths)
        self.paths.extend(paths)

    def rank(self, query: str, limit: int, within: list[int] | None = None, upto: int | None = None) -> Result:
        """The best ``limit`` paths matching every token of ``query``, and every matching index.

        ``within`` narrows the search to the matches of an earlier, shorter query; ``upto`` ranks only the first
        rows, so the caller knows which rows ``matched`` covers. An empty query matches all rows and keeps walk order.
        """
        tokens = [fold(t) for t in query.split()]
        pool = within if within is not None else range(len(self.paths) if upto is None else upto)
        if not tokens:
            matched = list(pool)
            return Result([Hit(i, ()) for i in matched[:limit]], matched)
        patterns = [(t, _pattern(t)) for t in tokens]
        # Numbers only: keeping a tuple per match sets off the garbage collector, which took longer than the matching.
        matched, costs = [], []
        folded = self._folded
        for i in pool:
            found = _score(patterns, folded[i])
            if found is not None:
                matched.append(i)
                costs.append(-found[0])
        best = [i for _cost, i in heapq.nsmallest(limit, zip(costs, matched, strict=True))]
        return Result([self._hit(i, tokens, patterns) for i in best], matched)

    def _hit(self, i: int, tokens: list[str], patterns: list[tuple[str, re.Pattern[str]]]) -> Hit:
        _total, starts = _score(patterns, self._folded[i]) or (0.0, [])
        return Hit(i, _positions(self.paths[i], self._folded[i], tokens, starts))
