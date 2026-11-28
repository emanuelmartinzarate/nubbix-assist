from dataclasses import dataclass, field
from typing import Callable

from assist.providers.base import LLMParams, LLMResult


@dataclass
class Call:
    system: str
    messages: list
    params: LLMParams


@dataclass
class FakeProvider:
    """Proveedor guionado: devuelve (o levanta) las respuestas en orden y registra las llamadas.

    Cada respuesta puede ser un str, una Exception o un callable (system, messages) -> str.
    """

    responses: list
    name: str = "fake"
    input_tokens: int = 100
    output_tokens: int = 50
    calls: list[Call] = field(default_factory=list)

    def complete(self, system, messages, params):
        self.calls.append(Call(system, [dict(m) for m in messages], params))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        if isinstance(response, Callable):
            response = response(system, messages)
        return LLMResult(
            text=response,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            latency_s=0.01,
            model=params.model,
        )


import dataclasses

import pytest

from assist.config import load_settings


@pytest.fixture
def settings_tmp(tmp_path, monkeypatch):
    """Settings aisladas: métricas y caché en tmp, sin leer .env, modelo con precio conocido."""
    for var in ("LLM_PROVIDER", "JUDGE_PROVIDER", "CACHE_ENABLED", "CACHE_TTL_S", "EMBEDDING_PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    base = load_settings(env_file=None)
    return dataclasses.replace(
        base,
        anthropic_api_key="test-key",
        metrics_path=tmp_path / "metrics.jsonl",
        cache_dir=tmp_path / "cache",
    )


def last_metric(settings):
    import json

    return json.loads(settings.metrics_path.read_text(encoding="utf-8").splitlines()[-1])


class FakeEmbedder:
    """Embedder determinístico: bolsa de palabras hasheadas, normalizada. Sin red ni modelo."""

    name = "local"
    dims = 64
    last_usage_tokens = 0

    def __init__(self, model: str = "fake-model"):
        self.model = model
        self.calls = 0

    def _vec(self, text: str) -> list[float]:
        import hashlib
        import math

        v = [0.0] * self.dims
        for word in text.lower().split():
            v[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dims] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts):
        self.calls += 1
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        self.calls += 1
        return self._vec(text)


@pytest.fixture
def fake_embedder():
    return FakeEmbedder()


@pytest.fixture
def headers_chunks():
    from pathlib import Path

    from assist.corpus import load_corpus
    from ingest.chunking import chunk_corpus

    return chunk_corpus(load_corpus(Path("data/corpus")), "headers", load_settings(env_file=None))


@pytest.fixture
def built_index(tmp_path, headers_chunks, fake_embedder):
    """Índice headers construido con el embedder falso en tmp; devuelve (index_dir, embedder)."""
    from assist.index_store import write_index

    index_dir = tmp_path / "index"
    write_index(headers_chunks, fake_embedder, "headers", {"max_chars": 1200}, "sha-test", index_dir)
    return index_dir, fake_embedder
