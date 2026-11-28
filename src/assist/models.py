"""Tipos de datos compartidos entre ingesta, consulta y evals."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # "<archivo>_<n>", n correlativo por documento dentro de la estrategia
    source: str
    section: str
    strategy: str
    chunk_index: int
    char_start: int  # offsets sobre el texto original del documento
    char_end: int
    text: str


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: Chunk
    score: float  # RRF en modo hybrid; similitud coseno en vector; score BM25 en bm25
    vector_rank: int | None  # posición 1-based en el ranking vectorial (None si no se usó)
    lexical_rank: int | None  # posición 1-based en el ranking BM25 (None si no se usó)


from pydantic import BaseModel, ConfigDict  # noqa: E402


class RelatedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    source: str
    section: str
    content: str
    score: float  # score RRF del retrieval híbrido (no está en escala 0-1)


class AssistResponse(BaseModel):
    """Contrato de salida de la consigna: {user_question, system_answer, chunks_related}."""

    model_config = ConfigDict(extra="forbid")

    user_question: str
    system_answer: str
    chunks_related: list[RelatedChunk]
