"""Búsqueda vectorial, léxica (BM25) e híbrida con Reciprocal Rank Fusion."""

from assist.embeddings import Embedder
from assist.index_store import Index
from assist.models import RetrievedChunk

MODES = ("vector", "bm25", "hybrid")


def rrf_fuse(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """score(d) = Σ 1 / (k + posición de d en cada ranking). Empates: orden de primera aparición."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for position, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + position)
    return sorted(scores.items(), key=lambda item: -item[1])


def retrieve(
    query: str, index: Index, embedder: Embedder, mode: str = "hybrid", top_k: int = 5, rrf_k: int = 60,
) -> list[RetrievedChunk]:
    if mode not in MODES:
        raise ValueError(f"modo desconocido: {mode!r} (opciones: {', '.join(MODES)})")
    # Cada búsqueda rankea la colección completa (el corpus es chico) antes de fusionar.
    n = len(index.chunks)
    vector = index.vector_search(embedder.embed_query(query), n) if mode != "bm25" else []
    lexical = index.lexical.search(query) if mode != "vector" else []
    v_rank = {cid: i for i, (cid, _) in enumerate(vector, start=1)}
    l_rank = {cid: i for i, (cid, _) in enumerate(lexical, start=1)}

    if mode == "vector":
        ranked = vector
    elif mode == "bm25":
        ranked = lexical
    else:
        ranked = rrf_fuse([[cid for cid, _ in vector], [cid for cid, _ in lexical]], k=rrf_k)

    return [
        RetrievedChunk(
            chunk=index.chunks[cid], score=round(score, 6),
            vector_rank=v_rank.get(cid), lexical_rank=l_rank.get(cid),
        )
        for cid, score in ranked[:top_k]
    ]
