"""Índices persistidos: colección Chroma (vectorial) + BM25 en JSON (léxico) + ficha por colección.

Layout en index_dir:
  chroma/                         PersistentClient de Chroma, una colección por estrategia × embedder
  bm25/<collection>.json          índice léxico, uno por colección (así re-ingestar con un embedder
                                  no pisa el BM25 que lee la colección del otro)
  manifests/<collection>.json     ficha: corpus, estrategia, parámetros, modelo, dimensiones
"""

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import chromadb
from chromadb.errors import NotFoundError

from assist.config import ConfigError
from assist.embeddings import Embedder
from assist.lexical import LexicalIndex
from assist.models import Chunk


class IndexNotFoundError(Exception):
    """No existe el índice pedido: hay que correr la ingesta."""


class IndexMismatchError(Exception):
    """El índice se construyó con otro modelo de embeddings que el configurado."""


@dataclass(frozen=True)
class Manifest:
    collection: str
    strategy: str
    strategy_params: dict
    embedder: str
    embedding_model: str
    dims: int
    corpus_sha256: str
    chunk_count: int
    created_at: str
    distance: str = "cosine"


def collection_name(strategy: str, embedder_name: str) -> str:
    return f"{strategy}__{embedder_name}"


def ingest_command(strategy: str, embedder_name: str) -> str:
    return f"python -m ingest.ingest --strategy {strategy} --embedder {embedder_name}"


def _client(index_dir: Path):
    return chromadb.PersistentClient(
        path=str(Path(index_dir) / "chroma"), settings=chromadb.Settings(anonymized_telemetry=False)
    )


def _manifest_path(index_dir: Path, collection: str) -> Path:
    return Path(index_dir) / "manifests" / f"{collection}.json"


def _lexical_path(index_dir: Path, collection: str) -> Path:
    return Path(index_dir) / "bm25" / f"{collection}.json"


def write_index(
    chunks: list[Chunk], embedder: Embedder, strategy: str, strategy_params: dict, corpus_sha256: str,
    index_dir: Path,
) -> Manifest:
    if not chunks:
        raise ConfigError("no hay chunks para indexar: revisá CORPUS_DIR (no se encontraron documentos .md)")
    name = collection_name(strategy, embedder.name)
    # Se embebe antes de borrar nada: si el embedder falla, el índice anterior queda intacto.
    vectors = embedder.embed_documents([c.text for c in chunks])
    client = _client(index_dir)
    if name in [c.name if hasattr(c, "name") else c for c in client.list_collections()]:
        client.delete_collection(name)  # idempotente: re-ingestar reemplaza
    collection = client.create_collection(name, metadata={"hnsw:space": "cosine"})
    collection.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=vectors,
        documents=[c.text for c in chunks],
        metadatas=[
            {"source": c.source, "section": c.section, "strategy": c.strategy, "chunk_index": c.chunk_index,
             "char_start": c.char_start, "char_end": c.char_end}
            for c in chunks
        ],
    )
    LexicalIndex.build(chunks).save(_lexical_path(index_dir, name))
    manifest = Manifest(
        collection=name, strategy=strategy, strategy_params=strategy_params, embedder=embedder.name,
        embedding_model=embedder.model, dims=len(vectors[0]) if vectors else embedder.dims,
        corpus_sha256=corpus_sha256, chunk_count=len(chunks),
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    path = _manifest_path(index_dir, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(manifest), ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


class Index:
    def __init__(self, manifest: Manifest, collection, chunks: dict[str, Chunk], lexical: LexicalIndex):
        self.manifest = manifest
        self.chunks = chunks
        self.lexical = lexical
        self._collection = collection

    def vector_search(self, query_vec: list[float], n: int) -> list[tuple[str, float]]:
        n = min(n, len(self.chunks))
        result = self._collection.query(query_embeddings=[query_vec], n_results=n, include=["distances"])
        return [(cid, 1.0 - float(d)) for cid, d in zip(result["ids"][0], result["distances"][0])]


def open_index(strategy: str, embedder_name: str, index_dir: Path, embedder_model: str) -> Index:
    name = collection_name(strategy, embedder_name)
    path = _manifest_path(index_dir, name)
    missing = IndexNotFoundError(
        f"no existe el índice {name!r} en {index_dir}. Construilo con: {ingest_command(strategy, embedder_name)}"
    )
    if not path.exists() or not _lexical_path(index_dir, name).exists():
        raise missing
    manifest = Manifest(**json.loads(path.read_text(encoding="utf-8")))
    if manifest.embedding_model != embedder_model:
        raise IndexMismatchError(
            f"el índice {name!r} se construyó con {manifest.embedding_model!r} y la consulta usa {embedder_model!r}. "
            f"Re-ingestá con: {ingest_command(strategy, embedder_name)}"
        )
    try:
        collection = _client(index_dir).get_collection(name)
    except (NotFoundError, ValueError) as e:  # ficha sin colección: una ingesta anterior quedó a medias
        raise missing from e
    data = collection.get(include=["documents", "metadatas"])
    chunks = {
        cid: Chunk(chunk_id=cid, source=m["source"], section=m["section"], strategy=m["strategy"],
                   chunk_index=m["chunk_index"], char_start=m["char_start"], char_end=m["char_end"], text=doc)
        for cid, doc, m in zip(data["ids"], data["documents"], data["metadatas"])
    }
    return Index(manifest, collection, chunks, LexicalIndex.load(_lexical_path(index_dir, name)))
