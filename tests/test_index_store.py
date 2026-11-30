import json

import pytest

from assist.index_store import (
    IndexMismatchError, IndexNotFoundError, collection_name, open_index, write_index,
)


def test_collection_name():
    assert collection_name("fixed", "openai") == "fixed__openai"


def test_write_and_open_roundtrip(built_index, headers_chunks):
    index_dir, emb = built_index
    index = open_index("headers", "local", index_dir, emb.model)
    assert len(index.chunks) == len(headers_chunks) == 18
    original = headers_chunks[3]
    assert index.chunks[original.chunk_id] == original
    hits = index.vector_search(emb.embed_query("vacaciones portal de People"), 5)
    assert len(hits) == 5 and all(cid in index.chunks for cid, _ in hits)
    assert hits[0][1] >= hits[-1][1]
    assert index.lexical.search("vacaciones")[0][0] in index.chunks


def test_reingest_replaces_collection(built_index, headers_chunks):
    index_dir, emb = built_index
    write_index(headers_chunks[:5], emb, "headers", {}, "sha2", index_dir)
    index = open_index("headers", "local", index_dir, emb.model)
    assert len(index.chunks) == 5 and index.manifest.chunk_count == 5
    assert len(index.vector_search(emb.embed_query("x"), 18)) == 5


def test_open_missing_index_raises_not_found_with_command(tmp_path):
    with pytest.raises(IndexNotFoundError, match=r"python -m ingest\.ingest --strategy fixed --embedder openai"):
        open_index("fixed", "openai", tmp_path / "nada", "m")


def test_open_with_other_model_raises_mismatch(built_index):
    index_dir, _ = built_index
    with pytest.raises(IndexMismatchError, match="fake-model"):
        open_index("headers", "local", index_dir, "otro-modelo")


def test_manifest_records_params_and_hash(built_index):
    index_dir, emb = built_index
    data = json.loads((index_dir / "manifests" / "headers__local.json").read_text(encoding="utf-8"))
    assert data["strategy_params"] == {"max_chars": 1200} and data["corpus_sha256"] == "sha-test"
    assert data["embedding_model"] == "fake-model" and data["dims"] == 64 and data["distance"] == "cosine"
    assert data["chunk_count"] == 18 and data["created_at"]


# --- code review ---

def test_bm25_is_per_collection(tmp_path, headers_chunks, fake_embedder):
    """Re-ingestar con un embedder no pisa el BM25 que usa la colección del otro."""
    from tests.conftest import FakeEmbedder

    other = FakeEmbedder("other-model")
    other.name = "openai"
    write_index(headers_chunks, other, "headers", {}, "sha", tmp_path)
    write_index(headers_chunks[:3], fake_embedder, "headers", {}, "sha", tmp_path)
    index = open_index("headers", "openai", tmp_path, "other-model")
    assert set(index.lexical.chunk_ids) == set(index.chunks) and len(index.chunks) == 18


def test_failed_reingest_keeps_previous_index(built_index, headers_chunks):
    index_dir, emb = built_index

    class Boom(type(emb)):
        def embed_documents(self, texts):
            raise RuntimeError("embedding caído")

    with pytest.raises(RuntimeError):
        write_index(headers_chunks, Boom(emb.model), "headers", {}, "sha", index_dir)
    assert len(open_index("headers", "local", index_dir, emb.model).chunks) == 18


def test_missing_collection_is_index_not_found(built_index):
    from assist.index_store import _client

    index_dir, emb = built_index
    _client(index_dir).delete_collection("headers__local")
    with pytest.raises(IndexNotFoundError, match="ingest.ingest --strategy headers"):
        open_index("headers", "local", index_dir, emb.model)


def test_empty_chunks_refused_before_touching_index(built_index):
    from assist.config import ConfigError

    index_dir, emb = built_index
    with pytest.raises(ConfigError):
        write_index([], emb, "headers", {}, "sha", index_dir)
    assert len(open_index("headers", "local", index_dir, emb.model).chunks) == 18
