"""Métricas de retrieval contra los chunks esperados del golden dataset (sin LLM)."""

from collections import defaultdict


def precision_at_k(retrieved: list[str], expected: set[str], k: int) -> float:
    return sum(1 for cid in retrieved[:k] if cid in expected) / k


def recall_at_k(retrieved: list[str], expected: set[str], k: int) -> float:
    return sum(1 for cid in set(retrieved[:k]) if cid in expected) / len(expected) if expected else 0.0


def hit_at_k(retrieved: list[str], expected: set[str], k: int) -> float:
    return 1.0 if any(cid in expected for cid in retrieved[:k]) else 0.0


def reciprocal_rank(retrieved: list[str], expected: set[str]) -> float:
    for position, cid in enumerate(retrieved, start=1):
        if cid in expected:
            return 1.0 / position
    return 0.0


def _metrics(rows: list[dict], ks) -> dict:
    out: dict = {"n": len(rows)}
    for k in ks:
        for name, fn in (("precision", precision_at_k), ("recall", recall_at_k), ("hit", hit_at_k)):
            values = [fn(r["retrieved"], set(r["expected"]), k) for r in rows]
            out[f"{name}@{k}"] = round(sum(values) / len(values), 4) if values else 0.0
    rr = [reciprocal_rank(r["retrieved"], set(r["expected"])) for r in rows]
    out["mrr"] = round(sum(rr) / len(rr), 4) if rr else 0.0
    return out


def summarize(rows: list[dict], ks=(1, 3, 5)) -> dict:
    by_type = defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r)
    return {"overall": _metrics(rows, ks), "by_type": {t: _metrics(rs, ks) for t, rs in sorted(by_type.items())}}
