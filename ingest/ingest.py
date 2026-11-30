"""Ingesta de punta a punta: corpus -> chunks -> embeddings -> Chroma + BM25 + ficha.

Uso:
    python -m ingest.ingest --strategy headers
    python -m ingest.ingest --strategy fixed --embedder openai
"""

import argparse
import sys
from pathlib import Path

from assist.config import ConfigError, load_settings
from assist.corpus import corpus_hash, load_corpus
from assist.embeddings import EMBEDDERS, get_embedder
from assist.index_store import write_index
from ingest.chunking import STRATEGIES, chunk_corpus


def strategy_params(strategy: str, settings) -> dict:
    if strategy == "fixed":
        return {"size": settings.fixed_chunk_size, "overlap": settings.fixed_chunk_overlap}
    return {"max_chars": settings.headers_max_chars}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construye el índice de Nubbix Assist para una estrategia.")
    parser.add_argument("--strategy", required=True, help=f"estrategia de chunking ({', '.join(STRATEGIES)})")
    parser.add_argument("--embedder", default=None, help=f"modelo de embeddings ({', '.join(EMBEDDERS)})")
    parser.add_argument("--index-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        if args.strategy not in STRATEGIES:
            raise ConfigError(f"estrategia desconocida: {args.strategy!r} (opciones: {', '.join(STRATEGIES)})")
        index_dir = args.index_dir or settings.index_dir
        embedder = get_embedder(args.embedder or settings.embedding_provider, settings)
        docs = load_corpus(settings.corpus_dir)
        chunks = chunk_corpus(docs, args.strategy, settings)
        manifest = write_index(
            chunks, embedder, args.strategy, strategy_params(args.strategy, settings), corpus_hash(docs), index_dir
        )
    except ConfigError as e:
        print(f"error de configuración: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # embedder o Chroma: el índice anterior queda intacto (se embebe antes de borrar)
        print(f"error durante la ingesta: {e}", file=sys.stderr)
        return 1
    print(
        f"{manifest.chunk_count} chunks indexados en la colección {manifest.collection} "
        f"({manifest.embedding_model}, {manifest.dims} dims). Ficha: {index_dir}/manifests/{manifest.collection}.json"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
