"""Runner de evals de Nubbix Assist. Retrieval (sin LLM) y generación (groundedness) por separado.

Uso:
    python evals/runner.py retrieval                       # headers+fixed × local+openai × vector/bm25/hybrid
    python evals/runner.py retrieval --embedders local
    python evals/runner.py generation --strategies headers fixed
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assist.config import ConfigError, load_settings  # noqa: E402
from assist.embeddings import EMBEDDERS, get_embedder  # noqa: E402
from assist.index_store import IndexMismatchError, IndexNotFoundError, open_index  # noqa: E402
from assist.retrieval import MODES, retrieve  # noqa: E402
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings()
        if args.kind == "retrieval":
            return run_retrieval(args, settings)
    except (ConfigError, IndexNotFoundError, IndexMismatchError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
