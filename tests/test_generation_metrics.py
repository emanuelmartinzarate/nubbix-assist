import pytest

from evals.generation_metrics import CostBudget, summarize_generation


def _row(qid, oos, refused, cited=(), retrieved=("a", "b"), g=None, cost=0.001, latency=1.0):
    return {"id": qid, "type": "out_of_scope" if oos else "direct", "out_of_scope": oos, "refused": refused,
            "cited": list(cited), "retrieved": list(retrieved), "groundedness": g,
            "grounded": None if g is None else g == 1.0, "cost_usd": cost, "latency_s": latency}


def test_refusals_excluded_from_groundedness():
    rows = [_row("q1", False, False, ["a"], g=1.0), _row("q2", False, False, ["b"], g=0.5),
            _row("q3", False, True), _row("q4", True, True)]
    s = summarize_generation(rows)
    assert s["groundedness_mean"] == pytest.approx(0.75)
    assert s["grounded_rate"] == pytest.approx(0.5)
    assert s["n_judged"] == 2
    assert s["answers_with_citation_rate"] == 1.0
    assert s["citations_in_retrieved_rate"] == 1.0


def test_correct_and_false_refusal_rates():
    rows = [_row("q1", True, True), _row("q2", True, False, ["a"], g=0.0), _row("q3", False, True),
            _row("q4", False, False, ["a"], g=1.0), _row("q5", False, False, ["a"], g=1.0),
            _row("q6", False, False, ["a"], g=1.0)]
    s = summarize_generation(rows)
    assert s["correct_refusal_rate"] == pytest.approx(0.5)
    assert s["false_refusal_rate"] == pytest.approx(0.25)
    assert s["cost_usd"] == pytest.approx(0.006)
    assert s["latency_p50_s"] == 1.0 and s["latency_p95_s"] == 1.0


def test_errors_are_counted_not_scored():
    rows = [_row("q1", False, False, ["a"], g=1.0), {**_row("q2", False, False), "error": "boom"}]
    s = summarize_generation(rows)
    assert s["n_errors"] == 1 and s["n_judged"] == 1


def test_cost_budget():
    b = CostBudget(0.01)
    b.add(0.006)
    assert not b.exceeded
    b.add(0.005)
    assert b.exceeded and b.spent == pytest.approx(0.011)


def test_latency_ignores_cache_hits():
    rows = [_row("q1", False, False, ["a"], g=1.0, latency=2.0),
            {**_row("q2", False, False, ["a"], g=1.0, latency=0.01), "cache_hit": True}]
    s = summarize_generation(rows)
    assert s["latency_p50_s"] == 2.0 and s["n_cache_hits"] == 1
