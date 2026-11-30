"""Estrategias de chunking: por encabezados (estructura) y por tamaño fijo con overlap."""

import re

from assist.config import Settings
from assist.corpus import Document
from assist.models import Chunk

STRATEGIES = ("headers", "fixed")
_SECTION = re.compile(r"^## (.+)$", re.M)


def _trimmed(text: str, start: int, end: int) -> tuple[int, int]:
    body = text[start:end]
    lead = len(body) - len(body.lstrip())
    return start + lead, start + len(body.rstrip())


def _sections(doc: Document) -> list[tuple[str, int, int]]:
    """(título, inicio, fin) del cuerpo de cada sección ##, sin espacios en los bordes.

    El texto entre el título "# " y la primera sección (o el documento entero si no tiene
    secciones "##") va como una sección más con el título del documento, para no perderlo.
    """
    matches = list(_SECTION.finditer(doc.text))
    out = []
    pre_end = matches[0].start() if matches else len(doc.text)
    title = re.match(r"[ \t]*# [^\n]*\n?", doc.text)
    s, e = _trimmed(doc.text, title.end() if title else 0, pre_end)
    if e > s:
        out.append((doc.title, s, e))
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(doc.text)
        body = doc.text[start:end]
        lead = len(body) - len(body.lstrip())
        out.append((m.group(1).strip(), start + lead, start + len(body.rstrip())))
    return out


def chunk_headers(doc: Document, max_chars: int = 1200) -> list[Chunk]:
    pieces: list[tuple[str, int, int]] = []
    for section, start, end in _sections(doc):
        prefix = f"# {doc.title}\n## {section}\n"
        if len(prefix) + end - start <= max_chars:
            pieces.append((section, start, end))
            continue
        # Sección larga: se agrupan líneas completas; cada parte repite los encabezados.
        group_start = group_end = None
        for line in re.finditer(r"[^\n]+", doc.text[start:end]):
            l_start, l_end = start + line.start(), start + line.end()
            if group_start is not None and len(prefix) + l_end - group_start > max_chars:
                pieces.append((section, group_start, group_end))
                group_start = None
            if group_start is None:
                group_start = l_start
            group_end = l_end
        if group_start is not None:
            pieces.append((section, group_start, group_end))
    return [
        Chunk(
            chunk_id=f"{doc.source}_{i}", source=doc.source, section=section, strategy="headers",
            chunk_index=i, char_start=s, char_end=e, text=f"# {doc.title}\n## {section}\n{doc.text[s:e]}",
        )
        for i, (section, s, e) in enumerate(pieces)
    ]


def _section_at(doc: Document, pos: int) -> str:
    current = doc.title
    for m in _SECTION.finditer(doc.text):
        if m.start() > pos:
            break
        current = m.group(1).strip()
    return current


def chunk_fixed(doc: Document, size: int = 300, overlap: int = 60) -> list[Chunk]:
    text, n = doc.text, len(doc.text)
    spans: list[tuple[int, int]] = []
    start = 0
    while start < n and text[start].isspace():
        start += 1
    while start < n:
        end = min(start + size, n)
        if end < n:
            # Retrocede al último espacio para no partir palabras.
            cut = max(text.rfind(" ", start + 1, end + 1), text.rfind("\n", start + 1, end + 1))
            if cut > start:
                end = cut
        spans.append((start, end))
        if end >= n:
            break
        nxt = max(end - overlap, start + 1)
        while nxt < end and not text[nxt - 1].isspace():  # avanza al comienzo de la próxima palabra
            nxt += 1
        while nxt < n and text[nxt].isspace():
            nxt += 1
        if not text[nxt:].strip():
            break
        start = nxt
    return [
        Chunk(
            chunk_id=f"{doc.source}_{i}", source=doc.source, section=_section_at(doc, s), strategy="fixed",
            chunk_index=i, char_start=s, char_end=e, text=text[s:e],
        )
        for i, (s, e) in enumerate(spans)
    ]


def chunk_corpus(docs: list[Document], strategy: str, settings: Settings) -> list[Chunk]:
    if strategy == "headers":
        return [c for d in docs for c in chunk_headers(d, settings.headers_max_chars)]
    if strategy == "fixed":
        return [c for d in docs for c in chunk_fixed(d, settings.fixed_chunk_size, settings.fixed_chunk_overlap)]
    raise ValueError(f"estrategia desconocida: {strategy!r} (opciones: {', '.join(STRATEGIES)})")
