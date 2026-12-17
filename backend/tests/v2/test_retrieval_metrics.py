"""Tests for app/v2/metrics/retrieval.py (M1 step 2).

Every expected value here can be checked by hand; see section 6 of the M1
design doc. Add at least two tests of your own at the bottom.
"""

from __future__ import annotations

import math
import random

import pytest

from app.v2.metrics.retrieval import (
    Aggregate,
    aggregate,
    hit_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

# The worked example from the design doc.
RANKED = ["c3", "c1", "c7", "c2", "c5"]
RELEVANT = {"c1": 1.0, "c2": 1.0, "c9": 1.0}

LOG2_3 = math.log2(3)  # discount at rank 2
LOG2_5 = math.log2(5)  # discount at rank 4


# --- worked example -------------------------------------------------------


def test_worked_example_at_5():
    assert hit_at_k(RANKED, RELEVANT, 5) == 1.0
    assert recall_at_k(RANKED, RELEVANT, 5) == pytest.approx(2 / 3)
    assert precision_at_k(RANKED, RELEVANT, 5) == pytest.approx(0.4)
    assert reciprocal_rank(RANKED, RELEVANT) == pytest.approx(0.5)
    dcg = 1 / LOG2_3 + 1 / LOG2_5
    idcg = 1 + 1 / LOG2_3 + 1 / 2
    assert ndcg_at_k(RANKED, RELEVANT, 5) == pytest.approx(dcg / idcg)
    assert ndcg_at_k(RANKED, RELEVANT, 5) == pytest.approx(0.498, abs=1e-3)


def test_worked_example_at_1():
    assert hit_at_k(RANKED, RELEVANT, 1) == 0.0
    assert recall_at_k(RANKED, RELEVANT, 1) == 0.0
    assert precision_at_k(RANKED, RELEVANT, 1) == 0.0
    assert ndcg_at_k(RANKED, RELEVANT, 1) == 0.0


def test_worked_example_at_2():
    assert hit_at_k(RANKED, RELEVANT, 2) == 1.0
    assert recall_at_k(RANKED, RELEVANT, 2) == pytest.approx(1 / 3)
    assert precision_at_k(RANKED, RELEVANT, 2) == pytest.approx(0.5)
    # IDCG@2 uses only the best 2 of the 3 relevant ids.
    assert ndcg_at_k(RANKED, RELEVANT, 2) == pytest.approx((1 / LOG2_3) / (1 + 1 / LOG2_3))


# --- perfect and empty rankings ------------------------------------------


def test_perfect_ranking_scores_one():
    ranked = ["a", "b", "x"]
    relevance = {"a": 1.0, "b": 1.0}
    assert recall_at_k(ranked, relevance, 2) == 1.0
    assert precision_at_k(ranked, relevance, 2) == 1.0
    assert reciprocal_rank(ranked, relevance) == 1.0
    assert ndcg_at_k(ranked, relevance, 2) == pytest.approx(1.0)


def test_nothing_relevant_retrieved_scores_zero():
    ranked = ["x", "y", "z"]
    relevance = {"a": 1.0}
    assert hit_at_k(ranked, relevance, 3) == 0.0
    assert recall_at_k(ranked, relevance, 3) == 0.0
    assert precision_at_k(ranked, relevance, 3) == 0.0
    assert reciprocal_rank(ranked, relevance) == 0.0
    assert ndcg_at_k(ranked, relevance, 3) == 0.0


def test_empty_ranking_with_relevant_ids_scores_zero():
    relevance = {"a": 1.0}
    assert recall_at_k([], relevance, 3) == 0.0
    assert precision_at_k([], relevance, 3) == 0.0
    assert reciprocal_rank([], relevance) == 0.0
    assert ndcg_at_k([], relevance, 3) == 0.0


# --- agreed conventions ---------------------------------------------------


@pytest.mark.parametrize(
    "metric",
    [
        lambda r, rel: hit_at_k(r, rel, 3),
        lambda r, rel: recall_at_k(r, rel, 3),
        lambda r, rel: precision_at_k(r, rel, 3),
        lambda r, rel: reciprocal_rank(r, rel),
        lambda r, rel: ndcg_at_k(r, rel, 3),
    ],
)
def test_no_relevant_evidence_is_undefined(metric):
    assert metric(["a", "b"], {}) is None


def test_precision_divides_by_k_even_when_fewer_results():
    # One relevant result returned when 5 were asked for: 1/5, not 1/1.
    assert precision_at_k(["a"], {"a": 1.0}, 5) == pytest.approx(0.2)
    assert recall_at_k(["a"], {"a": 1.0}, 5) == 1.0
    assert ndcg_at_k(["a"], {"a": 1.0}, 5) == pytest.approx(1.0)


def test_k_larger_than_ranking_uses_whole_ranking():
    assert recall_at_k(RANKED, RELEVANT, 50) == pytest.approx(2 / 3)


@pytest.mark.parametrize("bad_k", [0, -1])
def test_k_below_one_is_rejected(bad_k):
    for metric in (hit_at_k, recall_at_k, precision_at_k, ndcg_at_k):
        with pytest.raises(ValueError):
            metric(RANKED, RELEVANT, bad_k)


def test_duplicate_ids_in_ranking_are_rejected():
    for metric in (
        lambda: hit_at_k(["a", "a"], {"a": 1.0}, 2),
        lambda: recall_at_k(["a", "a"], {"a": 1.0}, 2),
        lambda: precision_at_k(["a", "a"], {"a": 1.0}, 2),
        lambda: reciprocal_rank(["a", "b", "a"], {"a": 1.0}),
        lambda: ndcg_at_k(["a", "a"], {"a": 1.0}, 2),
    ):
        with pytest.raises(ValueError):
            metric()


@pytest.mark.parametrize("grade", [0.0, -1.0])
def test_non_positive_grades_are_rejected(grade):
    with pytest.raises(ValueError):
        recall_at_k(["a"], {"a": grade}, 1)


def test_inputs_are_not_mutated():
    ranked = list(RANKED)
    relevance = dict(RELEVANT)
    ndcg_at_k(ranked, relevance, 5)
    recall_at_k(ranked, relevance, 5)
    assert ranked == RANKED and relevance == RELEVANT


# --- graded relevance -----------------------------------------------------


def test_graded_ndcg():
    # a has grade 0.5 at rank 1, c has grade 1.0 at rank 3.
    ranked = ["a", "b", "c"]
    relevance = {"a": 0.5, "c": 1.0}
    dcg = 0.5 / 1 + 1.0 / 2  # log2(2) = 1, log2(4) = 2
    idcg = 1.0 / 1 + 0.5 / LOG2_3  # ideal order: c then a
    assert ndcg_at_k(ranked, relevance, 3) == pytest.approx(dcg / idcg)


def test_grades_do_not_change_binary_metrics():
    # Recall/precision/hit/RR only ask "relevant or not" (grade > 0).
    graded = {"c1": 0.3, "c2": 0.9, "c9": 1.0}
    assert recall_at_k(RANKED, graded, 5) == recall_at_k(RANKED, RELEVANT, 5)
    assert precision_at_k(RANKED, graded, 5) == precision_at_k(RANKED, RELEVANT, 5)
    assert reciprocal_rank(RANKED, graded) == reciprocal_rank(RANKED, RELEVANT)


# --- cross-check against scikit-learn -------------------------------------


def test_ndcg_matches_scikit_learn_on_random_rankings():
    from sklearn.metrics import ndcg_score

    rng = random.Random(7)
    for _ in range(200):
        ids = [f"d{i}" for i in range(12)]
        rng.shuffle(ids)
        ranked = ids[:8]
        relevance = {
            doc: rng.choice([0.25, 0.5, 1.0, 2.0]) for doc in rng.sample(ids, rng.randint(1, 5))
        }
        k = rng.randint(1, len(ranked))
        # sklearn wants a score for every candidate: retrieved ids get scores in
        # rank order, everything else ranks below them.
        y_true = [[relevance.get(doc, 0.0) for doc in ids]]
        y_score = [[(len(ranked) - ranked.index(doc)) if doc in ranked else -1.0 for doc in ids]]
        expected = ndcg_score(y_true, y_score, k=k)
        assert ndcg_at_k(ranked, relevance, k) == pytest.approx(expected)


# --- aggregation ----------------------------------------------------------


def test_aggregate_skips_none_and_counts_it():
    assert aggregate([1.0, None, 0.0, 0.5]) == Aggregate(mean=0.5, count=3, skipped=1)


def test_aggregate_all_undefined():
    assert aggregate([None, None]) == Aggregate(mean=None, count=0, skipped=2)
    assert aggregate([]) == Aggregate(mean=None, count=0, skipped=0)


def test_mrr_is_mean_of_reciprocal_ranks():
    queries = [
        (["a", "b"], {"a": 1.0}),  # 1.0
        (["x", "a"], {"a": 1.0}),  # 0.5
        (["x", "y"], {"a": 1.0}),  # 0.0
        (["x"], {}),  # undefined, skipped
    ]
    result = aggregate([reciprocal_rank(r, rel) for r, rel in queries])
    assert result.mean == pytest.approx(0.5)
    assert (result.count, result.skipped) == (3, 1)


# --- your own tests go below ------------------------------------------------
