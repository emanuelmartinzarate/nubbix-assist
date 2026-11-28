"""Embedders intercambiables: local (multilingual-e5-small vía fastembed/ONNX, sin key) u OpenAI."""

from pathlib import Path
from typing import Any, Protocol

import numpy as np

from assist.config import ConfigError, Settings

EMBEDDERS = ("local", "openai")
MODELS_DIR = Path("data/models")
OPENAI_DIMS = {"text-embedding-3-small": 1536, "text-embedding-3-large": 3072}
_E5_DIMS = {"intfloat/multilingual-e5-small": 384}


class Embedder(Protocol):
    name: str
    model: str
    dims: int
    last_usage_tokens: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vec) -> list[float]:
    arr = np.asarray(vec, dtype=np.float64)
    norm = np.linalg.norm(arr)
    return (arr / norm if norm else arr).tolist()


def _fastembed_backend(model: str, cache_dir: Path):
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    # multilingual-e5-small no está en la lista nativa de fastembed: se registra su ONNX oficial de HF.
    if model in _E5_DIMS and model not in {m["model"] for m in TextEmbedding.list_supported_models()}:
        TextEmbedding.add_custom_model(
            model=model, pooling=PoolingType.MEAN, normalization=True,
            sources=ModelSource(hf=model), dim=_E5_DIMS[model], model_file="onnx/model.onnx",
        )
    return TextEmbedding(model, cache_dir=str(cache_dir))


class LocalEmbedder:
    name = "local"
    last_usage_tokens = 0

    def __init__(self, model: str, cache_dir: Path = MODELS_DIR, backend: Any | None = None):
        self.model = model
        self.dims = _E5_DIMS.get(model, 0)
        self._backend = backend or _fastembed_backend(model, cache_dir)
        # Los modelos e5 se entrenaron con prefijos distintos para consultas y pasajes.
        self._e5 = "e5" in model

    def _embed(self, texts: list[str], prefix: str) -> list[list[float]]:
        texts = [f"{prefix}{t}" for t in texts] if self._e5 else texts
        vectors = [_normalize(v) for v in self._backend.embed(texts)]
        if vectors and not self.dims:
            self.dims = len(vectors[0])
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "passage: ")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "query: ")[0]


class OpenAIEmbedder:
    name = "openai"

    def __init__(self, api_key: str, model: str, client: Any | None = None):
        import openai

        self.model = model
        self.dims = OPENAI_DIMS.get(model, 0)
        self.last_usage_tokens = 0
        self._client = client or openai.OpenAI(api_key=api_key, max_retries=3)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embeddings.create(model=self.model, input=texts)
        self.last_usage_tokens = response.usage.prompt_tokens
        return [_normalize(d.embedding) for d in response.data]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def get_embedder(name: str, settings: Settings) -> Embedder:
    if name == "local":
        return LocalEmbedder(settings.local_embedding_model)
    if name == "openai":
        if not settings.openai_api_key:
            raise ConfigError("Falta OPENAI_API_KEY para EMBEDDING_PROVIDER=openai (cargala en .env)")
        return OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
    raise ConfigError(f"embedder desconocido: {name!r} (opciones: {', '.join(EMBEDDERS)})")
