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
