"""Carga del corpus Markdown (data/corpus/*.md) y su huella para la ficha del índice."""

import hashlib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Document:
    source: str  # nombre de archivo, ej. "hr_policies.md"
    title: str  # texto del encabezado "# " inicial
    text: str


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def load_corpus(corpus_dir: Path) -> list[Document]:
    docs = []
    for path in sorted(Path(corpus_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        docs.append(Document(source=path.name, title=_title(text, path.stem), text=text))
    return docs


def corpus_hash(docs: list[Document]) -> str:
    h = hashlib.sha256()
    for doc in docs:
        h.update(doc.source.encode("utf-8") + b"\0" + doc.text.encode("utf-8") + b"\0")
    return h.hexdigest()
