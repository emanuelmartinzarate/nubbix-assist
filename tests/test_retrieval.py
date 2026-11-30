import pytest

from assist.index_store import open_index
from assist.retrieval import MODES, retrieve, rrf_fuse


def test_rrf_sums_reciprocal_ranks():
    fused = dict(rrf_fuse([["a", "b"], ["b", "c"]], k=60))
    assert list(dict(rrf_fuse([["a", "b"], ["b", "c"]], k=60)))[0] == "b"
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert fused["a"] == pytest.approx(1 / 61) and fused["c"] == pytest.approx(1 / 62)


def test_rrf_ties_are_stable():
    assert [cid for cid, _ in rrf_fuse([["a", "b"], ["b", "a"]], k=60)] == ["a", "b"]


@pytest.fixture
def index(built_index):
    index_dir, emb = built_index
    return open_index("headers", "local", index_dir, emb.model), emb


def test_retrieve_hybrid_returns_top_k_with_both_ranks(index):
    idx, emb = index
    results = retrieve("vacaciones anticipación portal", idx, emb, mode="hybrid", top_k=5)
    assert len(results) == 5
    assert all(r.vector_rank is not None for r in results)
    lexical_ids = {cid for cid, _ in idx.lexical.search("vacaciones anticipación portal")}
    assert results[0].lexical_rank is not None  # el top tiene coincidencia léxica
    assert all((r.lexical_rank is not None) == (r.chunk.chunk_id in lexical_ids) for r in results)
    assert [r.score for r in results] == sorted((r.score for r in results), reverse=True)
    assert results[0].chunk.chunk_id in idx.chunks


def test_retrieve_vector_mode_has_no_lexical_rank(index):
    idx, emb = index
    results = retrieve("vacaciones", idx, emb, mode="vector", top_k=3)
    assert len(results) == 3 and all(r.lexical_rank is None and r.vector_rank for r in results)


def test_retrieve_bm25_mode_has_no_vector_rank(index):
    idx, emb = index
    results = retrieve("vacaciones", idx, emb, mode="bm25", top_k=3)
    assert all(r.vector_rank is None and r.lexical_rank for r in results)


def test_hybrid_rescues_exact_term(index):
    idx, emb = index
    # El embedder falso no reconoce "¿#it-ops?" como palabra conocida; BM25 sí (tokens it, ops).
    hybrid = [r.chunk.section for r in retrieve("¿#it-ops?", idx, emb, mode="hybrid", top_k=5)]
    assert "Equipos de Trabajo y Hardware" in hybrid


def test_unknown_mode_lists_options(index):
    idx, emb = index
    with pytest.raises(ValueError, match="vector, bm25, hybrid"):
        retrieve("x", idx, emb, mode="dense")
    assert MODES == ("vector", "bm25", "hybrid")


def test_bm25_zero_scores_get_no_lexical_rank(index):
    idx, emb = index
    assert idx.lexical.search("zzzxq qwrty") == []
    results = retrieve("zzzxq qwrty", idx, emb, mode="hybrid", top_k=5)
    assert len(results) == 5 and all(r.lexical_rank is None for r in results)
    vector_only = retrieve("zzzxq qwrty", idx, emb, mode="vector", top_k=5)
    assert [r.chunk.chunk_id for r in results] == [r.chunk.chunk_id for r in vector_only]
