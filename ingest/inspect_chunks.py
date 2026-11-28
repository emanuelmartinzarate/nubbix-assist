"""Imprime los chunks de una estrategia para leerlos a ojo (sin indexar nada).

Uso: python -m ingest.inspect_chunks --strategy fixed
"""

import argparse
import sys

from assist.config import load_settings
from assist.corpus import load_corpus
from ingest.chunking import STRATEGIES, chunk_corpus


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Muestra los chunks de una estrategia.")
    parser.add_argument("--strategy", required=True, choices=STRATEGIES)
    args = parser.parse_args(argv)
    settings = load_settings()
    chunks = chunk_corpus(load_corpus(settings.corpus_dir), args.strategy, settings)
    for c in chunks:
        print(f"=== {c.chunk_id} · {c.section} · {len(c.text)} chars")
        print(c.text)
        print()
    print(f"{len(chunks)} chunks ({args.strategy})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
