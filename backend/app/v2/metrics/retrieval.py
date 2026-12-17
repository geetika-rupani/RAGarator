"""Deterministic retrieval metrics for one query.  (M1 step 2: Geetika implements.)

Read section 6 of the M1 design doc first. Conventions agreed there:

Inputs
    ranked     Retrieved ids in rank order. ranked[0] is rank 1.
    relevance  Mapping id -> grade (> 0). Ids not in the mapping have grade 0.
               Binary relevance: every grade is 1.0.
    k          Cutoff. Only the first k ids of `ranked` count.

Rules
    * R = set of ids in `relevance` (all have grade > 0).
    * If R is empty the metric is undefined: return None. The caller skips that
      query in averages and reports how many were skipped (see `aggregate`).
    * Precision@K always divides by k, even if fewer than k ids were returned.
    * Duplicate ids in `ranked`              -> raise ValueError.
    * k < 1                                  -> raise ValueError.
    * A grade <= 0 in `relevance`            -> raise ValueError
      (leave irrelevant ids out of the mapping instead).
    * nDCG uses linear gain: DCG@K = sum_{i=1..K} rel_i / log2(i + 1).

Keep every function pure: no I/O, no randomness, no mutation of inputs.
Hint: a small private helper that does the shared input validation keeps each
metric function short.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Optional


def hit_at_k(ranked: Sequence[str], relevance: Mapping[str, float], k: int) -> Optional[float]:
    """1.0 if any of the top-k ids is relevant, else 0.0. None if R is empty."""
    raise NotImplementedError


def recall_at_k(ranked: Sequence[str], relevance: Mapping[str, float], k: int) -> Optional[float]:
    """|top_k ∩ R| / |R|. None if R is empty."""
    raise NotImplementedError


def precision_at_k(
    ranked: Sequence[str], relevance: Mapping[str, float], k: int
) -> Optional[float]:
    """|top_k ∩ R| / k (always k, see module docstring). None if R is empty."""
    raise NotImplementedError


def reciprocal_rank(ranked: Sequence[str], relevance: Mapping[str, float]) -> Optional[float]:
    """1 / (rank of the first relevant id in `ranked`), 0.0 if none. None if R is empty.

    No k here: the caller decides how long `ranked` is. MRR is the mean of this
    value over queries (use `aggregate`).
    """
    raise NotImplementedError


def ndcg_at_k(ranked: Sequence[str], relevance: Mapping[str, float], k: int) -> Optional[float]:
    """DCG@k / IDCG@k with linear gain. None if R is empty.

    IDCG@k is the DCG@k of the ideal ranking: all grades in `relevance` sorted
    from highest to lowest (only the first k of them count).
    """
    raise NotImplementedError


@dataclass(frozen=True)
class Aggregate:
    """Macro average over queries, with undefined (None) values skipped."""

    mean: Optional[float]  # None if every value was None (or there were none)
    count: int  # number of queries that had a value
    skipped: int  # number of queries whose value was None


def aggregate(values: Sequence[Optional[float]]) -> Aggregate:
    """Average the per-query values, ignoring None but counting them as skipped."""
    raise NotImplementedError
