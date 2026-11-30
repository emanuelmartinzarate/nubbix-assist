"""Métricas de generación: groundedness, validez de citas, rechazo honesto, costo y latencia."""

import math
from dataclasses import dataclass


@dataclass
class CostBudget:
    """Tope de gasto por invocación del runner (recreado del M1)."""

    max_usd: float
    spent: float = 0.0

    def add(self, cost_usd: float) -> None:
        self.spent += cost_usd or 0.0

    @property
    def exceeded(self) -> bool:
        return self.spent >= self.max_usd


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 4) if xs else None


def _percentile(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return xs[max(0, math.ceil(p / 100 * len(xs)) - 1)]  # nearest-rank


def summarize_generation(rows: list[dict]) -> dict:
    ok = [r for r in rows if not r.get("error")]
    answered = [r for r in ok if not r["refused"]]
    judged = [r for r in answered if r.get("groundedness") is not None]
    oos = [r for r in ok if r["out_of_scope"]]
    in_scope = [r for r in ok if not r["out_of_scope"]]
    citations = [(c, r) for r in answered for c in r["cited"]]
    latencies = [r["latency_s"] for r in ok if r.get("latency_s") is not None and not r.get("cache_hit")]
    return {
        "n": len(rows),
        "n_errors": len(rows) - len(ok),
        "n_answered": len(answered),
        "n_judged": len(judged),
        "n_cache_hits": sum(1 for r in ok if r.get("cache_hit")),
        "groundedness_mean": _mean([r["groundedness"] for r in judged]),
        "grounded_rate": _mean([1.0 if r["grounded"] else 0.0 for r in judged]),
        "answers_with_citation_rate": _mean([1.0 if r["cited"] else 0.0 for r in answered]),
        "citations_in_retrieved_rate": _mean([1.0 if c in r["retrieved"] else 0.0 for c, r in citations]),
        "correct_refusal_rate": _mean([1.0 if r["refused"] and not r["cited"] else 0.0 for r in oos]),
        "false_refusal_rate": _mean([1.0 if r["refused"] else 0.0 for r in in_scope]),
        "cost_usd": round(sum(r.get("cost_usd") or 0.0 for r in rows), 6),
        "latency_p50_s": _percentile(latencies, 50),
        "latency_p95_s": _percentile(latencies, 95),
    }
