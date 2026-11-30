"""Runner de evals de Nubbix Assist. Retrieval (sin LLM) y generación (groundedness) por separado.

Uso:
    python evals/runner.py retrieval                       # headers+fixed × local+openai × vector/bm25/hybrid
    python evals/runner.py retrieval --embedders local
    python evals/runner.py generation --strategies headers fixed
"""

import argparse
import dataclasses
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assist.config import ConfigError, load_settings  # noqa: E402
from assist.embeddings import EMBEDDERS, get_embedder  # noqa: E402
from assist.generation import GenerationError, answer_question  # noqa: E402
from assist.index_store import IndexMismatchError, IndexNotFoundError, collection_name, open_index  # noqa: E402
from assist.providers import PROVIDERS, get_provider, model_for  # noqa: E402
from assist.providers.base import ProviderError  # noqa: E402
from assist.retrieval import MODES, retrieve  # noqa: E402
from evals.generation_metrics import CostBudget, summarize_generation  # noqa: E402
from evals.judge import JudgeError, judge_groundedness  # noqa: E402
from evals.retrieval_metrics import hit_at_k, summarize  # noqa: E402
from ingest.chunking import STRATEGIES  # noqa: E402

DEFAULT_DATASET = ROOT / "evals" / "dataset.jsonl"
RESULTS_DIR = ROOT / "evals" / "results"
KS = (1, 3, 5)


def load_dataset(path: Path, limit: int | None = None) -> list[dict]:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows[:limit] if limit else rows


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _write(results_dir: Path, kind: str, data: dict, markdown: str) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    base = results_dir / f"{_stamp()}_{kind}"
    base.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    base.with_suffix(".md").write_text(markdown, encoding="utf-8")
    return base


def _fmt(x: float) -> str:
    return f"{x:.3f}"


def retrieval_markdown(data: dict) -> str:
    k = data["k"]
    lines = [f"# Evals de retrieval — {data['timestamp']}", "",
             f"Dataset: `{data['dataset']}` · {data['n_questions']} preguntas dentro del alcance · top_k = {k}", ""]
    lines += ["## Estrategia × embedder × modo (k = %d)" % k, "",
              f"| Estrategia | Embedder | Modo | precision@{k} | recall@{k} | hit@{k} | MRR |", "|---|---|---|---|---|---|---|"]
    for run in data["runs"]:
        o = run["summary"]["overall"]
        lines.append(f"| {run['strategy']} | {run['embedder']} | {run['mode']} | {_fmt(o[f'precision@{k}'])} | "
                     f"{_fmt(o[f'recall@{k}'])} | {_fmt(o[f'hit@{k}'])} | {_fmt(o['mrr'])} |")
    lines += ["", "## Curva en k = 1, 3, 5 (modo hybrid)", "",
              "| Estrategia | Embedder | " + " | ".join(f"P@{x} | R@{x}" for x in KS) + " |",
              "|---|---|" + "---|---|" * len(KS)]
    for run in (r for r in data["runs"] if r["mode"] == "hybrid"):
        o = run["summary"]["overall"]
        lines.append(f"| {run['strategy']} | {run['embedder']} | "
                     + " | ".join(f"{_fmt(o[f'precision@{x}'])} | {_fmt(o[f'recall@{x}'])}" for x in KS) + " |")
    lines += ["", f"## Por tipo de pregunta (modo hybrid, recall@{k} / hit@{k})", ""]
    types = sorted({t for r in data["runs"] for t in r["summary"]["by_type"]})
    lines += ["| Estrategia | Embedder | " + " | ".join(types) + " |", "|---|---|" + "---|" * len(types)]
    for run in (r for r in data["runs"] if r["mode"] == "hybrid"):
        bt = run["summary"]["by_type"]
        lines.append(f"| {run['strategy']} | {run['embedder']} | " + " | ".join(
            f"{_fmt(bt[t][f'recall@{k}'])} / {_fmt(bt[t][f'hit@{k}'])}" if t in bt else "—" for t in types) + " |")
    lines += ["", f"## Qué rescata cada búsqueda (hit@{k})", ""]
    for key, rescue in data["rescues"].items():
        lines.append(f"- **{key}** — solo BM25 acierta: {', '.join(rescue['bm25_only']) or 'ninguna'}; "
                     f"solo vectorial acierta: {', '.join(rescue['vector_only']) or 'ninguna'}")
    return "\n".join(lines) + "\n"


def run_retrieval(args, settings) -> int:
    rows = [r for r in load_dataset(args.dataset, args.limit) if not r["out_of_scope"]]
    index_dir = args.index_dir or settings.index_dir
    depth = max(max(KS), args.k)
    runs, manifests, rescues = [], {}, {}
    for embedder_name in args.embedders:
        embedder = get_embedder(embedder_name, settings)
        for strategy in args.strategies:
            index = open_index(strategy, embedder_name, index_dir, embedder.model)
            manifests[index.manifest.collection] = index.manifest.__dict__
            per_mode = {}
            for mode in args.modes:
                out_rows = []
                for r in rows:
                    got = retrieve(r["question"], index, embedder, mode=mode, top_k=depth, rrf_k=settings.rrf_k)
                    out_rows.append({"id": r["id"], "type": r["type"], "question": r["question"],
                                     "expected": r["expected_chunks"][strategy],
                                     "retrieved": [g.chunk.chunk_id for g in got]})
                per_mode[mode] = out_rows
                runs.append({"strategy": strategy, "embedder": embedder_name, "mode": mode,
                             "summary": summarize(out_rows, KS), "rows": out_rows})
            if "vector" in per_mode and "bm25" in per_mode:
                hits = {m: {r["id"]: hit_at_k(r["retrieved"], set(r["expected"]), args.k) for r in per_mode[m]}
                        for m in ("vector", "bm25")}
                rescues[f"{strategy} · {embedder_name}"] = {
                    "bm25_only": [q for q in hits["bm25"] if hits["bm25"][q] and not hits["vector"][q]],
                    "vector_only": [q for q in hits["vector"] if hits["vector"][q] and not hits["bm25"][q]],
                }
    data = {"kind": "retrieval", "timestamp": _stamp(), "dataset": str(args.dataset), "k": args.k, "ks": list(KS),
            "n_questions": len(rows), "rrf_k": settings.rrf_k, "manifests": manifests, "rescues": rescues,
            "runs": runs}
    markdown = retrieval_markdown(data)
    base = _write(args.results_dir, "retrieval", data, markdown)
    print(markdown)
    print(f"Resultados: {base}.json y {base}.md", file=sys.stderr)
    return 0


class UsageError(Exception):
    """Combinación de argumentos inválida."""


def _manifest(index_dir: Path, strategy: str, embedder_name: str) -> dict | None:
    path = Path(index_dir) / "manifests" / f"{collection_name(strategy, embedder_name)}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.1f}%"


def generation_markdown(data: dict) -> str:
    lines = [f"# Evals de generación — {data['timestamp']}", "",
             f"Dataset: `{data['dataset']}` · generador: {data['provider']} (`{data['model']}`) · "
             f"juez: {data['judge']} (`{data['judge_model']}`) · embedder: {data['embedder']} · modo hybrid", ""]
    if data["partial"]:
        lines += [f"> **Corrida parcial:** se alcanzó el tope de costo (USD {data['max_cost_usd']}); "
                  "solo se evaluaron las preguntas listadas abajo.", ""]
    lines += ["## Resumen por estrategia", "",
              "| Estrategia | Preguntas | Groundedness media | Totalmente sostenidas | Con cita | "
              "Citas a recuperados | Rechazo correcto (OOS) | Rechazo indebido | Costo USD | p50 s | p95 s | En caché |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for run in data["runs"]:
        s = run["summary"]
        lines.append(
            f"| {run['strategy']} | {s['n']} | {_fmt(s['groundedness_mean']) if s['groundedness_mean'] is not None else '—'}"
            f" | {_pct(s['grounded_rate'])} | {_pct(s['answers_with_citation_rate'])} | "
            f"{_pct(s['citations_in_retrieved_rate'])} | {_pct(s['correct_refusal_rate'])} | "
            f"{_pct(s['false_refusal_rate'])} | {s['cost_usd']:.4f} | {s['latency_p50_s'] or '—'} | {s['latency_p95_s'] or '—'} | {s['n_cache_hits']} |")
    lines += ["", f"Costo total de la corrida: USD {data['cost_usd']:.4f}", ""]
    for run in data["runs"]:
        lines += [f"## Detalle — {run['strategy']}", "",
                  "| id | tipo | rechazó | citas | groundedness | afirmaciones no sostenidas |", "|---|---|---|---|---|---|"]
        for r in run["rows"]:
            if r.get("error"):
                lines.append(f"| {r['id']} | {r['type']} | error | — | — | {r['error'][:80]} |")
                continue
            unsupported = "; ".join(c["claim"] for c in r.get("claims") or [] if not c["supported"])
            g = "—" if r["groundedness"] is None else _fmt(r["groundedness"])
            lines.append(f"| {r['id']} | {r['type']} | {'sí' if r['refused'] else 'no'} | "
                         f"{', '.join(r['cited']) or '—'} | {g} | {unsupported.replace('|', '/') or '—'} |")
        lines.append("")
    return "\n".join(lines)


def run_generation(args, settings) -> int:
    provider_name = args.provider or settings.llm_provider
    judge_name = args.judge or settings.judge_provider
    if provider_name == judge_name:
        raise UsageError(f"el juez ({judge_name}) tiene que ser de otro proveedor que el generador ({provider_name})")
    embedder_name = args.embedder or settings.embedding_provider
    index_dir = args.index_dir or settings.index_dir
    settings = dataclasses.replace(settings, index_dir=index_dir, judge_provider=judge_name)
    use_cache = False if args.no_cache else None
    judge = get_provider(judge_name, settings)
    judge_model = model_for(judge_name, settings)
    budget = CostBudget(args.max_cost if args.max_cost is not None else settings.eval_max_cost_usd)
    rows_in = load_dataset(args.dataset, args.limit)
    runs, partial = [], False
    for strategy in args.strategies:
        out_rows = []
        for r in rows_in:
            if budget.exceeded:
                partial = True
                break
            row = {"id": r["id"], "type": r["type"], "question": r["question"], "out_of_scope": r["out_of_scope"],
                   "expected_answer": r["expected_answer"], "expected_chunks": r["expected_chunks"][strategy]}
            try:
                result = answer_question(r["question"], settings, strategy=strategy, embedder_name=embedder_name,
                                         provider_name=provider_name, use_cache=use_cache)
            except (GenerationError, ProviderError) as e:
                # Un error de una pregunta no corta la corrida; lo gastado igual cuenta para el tope.
                row.update(error=f"generación: {e}", refused=False, cited=[], retrieved=[],
                           cost_usd=getattr(e, "usage", {}).get("cost_usd", 0.0))
                result = None
            if result is not None:
                resp = result.response
                row.update(answer=resp.system_answer, refused=result.refused,
                           cited=[c.chunk_id for c in resp.chunks_related],
                           retrieved=[x.chunk.chunk_id for x in result.retrieved],
                           latency_s=round(result.usage["llm_latency_s"] + result.usage["retrieval_latency_s"], 4),
                           cache_hit=result.usage["cache_hit"], cost_usd=result.usage["cost_usd"])
                if result.refused:
                    row.update(groundedness=None, grounded=None, claims=None)
                else:
                    try:
                        verdict, jusage = judge_groundedness(resp.system_answer, resp.chunks_related, judge,
                                                             settings, model=judge_model, use_cache=use_cache)
                        row.update(groundedness=verdict.score, grounded=verdict.grounded, claims=verdict.claims)
                    except (JudgeError, ProviderError) as e:
                        # La respuesta generada se conserva; la fila queda como error y no entra en las métricas.
                        jusage = getattr(e, "usage", {})
                        row.update(error=f"juez: {e}", groundedness=None, grounded=None, claims=None)
                    row["judge_cost_usd"] = jusage.get("cost_usd", 0.0)
                    row["cost_usd"] = round(row["cost_usd"] + row["judge_cost_usd"], 8)
            budget.add(row["cost_usd"])
            out_rows.append(row)
            print(f"[{strategy}] {r['id']} costo acumulado USD {budget.spent:.4f}", file=sys.stderr)
        runs.append({"strategy": strategy, "manifest": _manifest(index_dir, strategy, embedder_name),
                     "summary": summarize_generation(out_rows), "rows": out_rows})
        if partial:
            break
    data = {"kind": "generation", "timestamp": _stamp(), "dataset": str(args.dataset), "provider": provider_name,
            "model": model_for(provider_name, settings), "judge": judge_name, "judge_model": judge_model,
            "embedder": embedder_name, "max_cost_usd": budget.max_usd, "partial": partial,
            "cost_usd": round(budget.spent, 6), "runs": runs}
    markdown = generation_markdown(data)
    base = _write(args.results_dir, "generation", data, markdown)
    print(markdown)
    print(f"Resultados: {base}.json y {base}.md", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evals de Nubbix Assist")
    sub = parser.add_subparsers(dest="kind", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--strategies", nargs="+", default=list(STRATEGIES), choices=STRATEGIES)
    common.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    common.add_argument("--index-dir", type=Path, default=None)
    common.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    common.add_argument("--limit", type=int, default=None)
    r = sub.add_parser("retrieval", parents=[common], help="precision, recall, hit rate y MRR (sin LLM)")
    r.add_argument("--embedders", nargs="+", default=list(EMBEDDERS), choices=EMBEDDERS)
    r.add_argument("--modes", nargs="+", default=list(MODES), choices=MODES)
    r.add_argument("--k", type=int, default=5)
    g = sub.add_parser("generation", parents=[common], help="groundedness, citas y rechazo (con LLM)")
    g.add_argument("--embedder", choices=EMBEDDERS, default=None)
    g.add_argument("--provider", choices=PROVIDERS, default=None)
    g.add_argument("--judge", choices=PROVIDERS, default=None)
    g.add_argument("--no-cache", action="store_true")
    g.add_argument("--max-cost", type=float, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings()
        if args.kind == "retrieval":
            return run_retrieval(args, settings)
        if args.kind == "generation":
            return run_generation(args, settings)
    except (ConfigError, IndexNotFoundError, IndexMismatchError, UsageError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
