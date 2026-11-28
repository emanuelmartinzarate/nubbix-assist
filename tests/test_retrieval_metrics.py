import pytest

from evals.retrieval_metrics import hit_at_k, precision_at_k, recall_at_k, reciprocal_rank, summarize


def test_precision_at_k():
    assert precision_at_k(["a", "b", "c", "d", "e"], {"a"}, 5) == 0.2
    assert precision_at_k(["a", "b"], {"a", "b"}, 1) == 1.0


def test_recall_at_k():
    assert recall_at_k(["a", "x"], {"a", "b"}, 5) == 0.5
    assert recall_at_k(["x", "a"], {"a"}, 1) == 0.0


def test_hit_at_k():
    assert hit_at_k(["x", "a"], {"a"}, 2) == 1.0 and hit_at_k(["x", "a"], {"a"}, 1) == 0.0


def test_reciprocal_rank():
    assert reciprocal_rank(["x", "a"], {"a"}) == 0.5
    assert reciprocal_rank(["x"], {"a"}) == 0.0


def test_k_larger_than_list_does_not_break():
    assert precision_at_k(["a"], {"a"}, 5) == 0.2 and recall_at_k(["a"], {"a"}, 5) == 1.0


def test_summarize_overall_and_by_type():
    rows = [
        {"type": "direct", "retrieved": ["a", "x", "y"], "expected": ["a"]},
        {"type": "synonym", "retrieved": ["x", "b", "y"], "expected": ["b"]},
    ]
    s = summarize(rows, ks=(1, 3))
    assert s["overall"]["recall@1"] == 0.5 and s["overall"]["recall@3"] == 1.0
    assert s["overall"]["mrr"] == pytest.approx(0.75) and s["overall"]["n"] == 2
    assert s["by_type"]["synonym"]["hit@1"] == 0.0 and s["by_type"]["direct"]["precision@1"] == 1.0
