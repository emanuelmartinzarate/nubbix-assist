import dataclasses
from types import SimpleNamespace

import numpy as np
import pytest

from assist.config import ConfigError
from assist.embeddings import EMBEDDERS, LocalEmbedder, OpenAIEmbedder, get_embedder


class FakeBackend:
    def __init__(self):
        self.seen = []

    def embed(self, texts):
        self.seen.extend(texts)
        return [np.array([3.0, 4.0]) for _ in texts]


def test_local_applies_e5_prefixes_and_normalizes():
    backend = FakeBackend()
    emb = LocalEmbedder("intfloat/multilingual-e5-small", backend=backend)
    docs = emb.embed_documents(["uno", "dos"])
    q = emb.embed_query("tres")
    assert backend.seen == ["passage: uno", "passage: dos", "query: tres"]
    assert docs[0] == pytest.approx([0.6, 0.8]) and q == pytest.approx([0.6, 0.8])
    assert emb.name == "local" and emb.last_usage_tokens == 0


class FakeEmbeddingsAPI:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        data = [SimpleNamespace(embedding=[1.0, 0.0, 0.0]) for _ in kwargs["input"]]
        return SimpleNamespace(data=data, usage=SimpleNamespace(prompt_tokens=11))


def test_openai_embedder_uses_client_and_counts_tokens():
    api = FakeEmbeddingsAPI()
    emb = OpenAIEmbedder("k", "text-embedding-3-small", client=SimpleNamespace(embeddings=api))
    vecs = emb.embed_documents(["a", "b"])
    assert api.kwargs["model"] == "text-embedding-3-small" and api.kwargs["input"] == ["a", "b"]
    assert vecs == [[1.0, 0.0, 0.0]] * 2 and emb.last_usage_tokens == 11
    assert emb.embed_query("c") == [1.0, 0.0, 0.0] and emb.name == "openai" and emb.dims == 1536


def test_get_embedder_openai_requires_key(settings_tmp):
    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        get_embedder("openai", dataclasses.replace(settings_tmp, openai_api_key=None))


def test_get_embedder_unknown_lists_options(settings_tmp):
    with pytest.raises(ConfigError, match="local, openai"):
        get_embedder("gemini", settings_tmp)
    assert EMBEDDERS == ("local", "openai")


@pytest.fixture(scope="module")
def local():
    from assist.config import load_settings

    return get_embedder("local", load_settings(env_file=None))


@pytest.mark.slow
def test_local_embedder_dims_and_determinism(local):
    a = local.embed_query("vacaciones")
    assert len(a) == local.dims == 384 and a == local.embed_query("vacaciones")


@pytest.mark.slow
def test_local_similarity_sanity(local):
    q = np.array(local.embed_query("plata por mes para internet en casa"))
    good, bad = (np.array(v) for v in local.embed_documents(
        ["El estipendio mensual para conectividad e insumos de Home Office", "Los backups se ejecutan cada 6 horas"]
    ))
    assert q @ good > q @ bad
