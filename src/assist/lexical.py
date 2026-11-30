"""Índice léxico BM25: lo construye y persiste la ingesta (JSON); la consulta solo lo carga."""

import json
import re
import unicodedata
from pathlib import Path

import snowballstemmer
from rank_bm25 import BM25Okapi

from assist.models import Chunk

TOKENIZER_ID = "lower+unaccent+snowball_es"
K1, B = 1.5, 0.75
_stemmer = snowballstemmer.stemmer("spanish")
_THOUSANDS = re.compile(r"(?<=\d)[.,](?=\d{3}(?!\d))")


def tokenize(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = _THOUSANDS.sub("", text)  # 45,000 / 45.000 -> 45000
    return _stemmer.stemWords(re.findall(r"[a-z0-9]+", text))


class LexicalIndex:
    def __init__(self, chunk_ids: list[str], tokens: list[list[str]]):
        self.chunk_ids = chunk_ids
        self.tokens = tokens
        self._bm25 = BM25Okapi(tokens, k1=K1, b=B)

    @classmethod
    def build(cls, chunks: list[Chunk]) -> "LexicalIndex":
        return cls([c.chunk_id for c in chunks], [tokenize(c.text) for c in chunks])

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "params": {"k1": K1, "b": B, "tokenizer": TOKENIZER_ID},
            "chunk_ids": self.chunk_ids,
            "tokens": self.tokens,
        }
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "LexicalIndex":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data["chunk_ids"], data["tokens"])

    def search(self, query: str) -> list[tuple[str, float]]:
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(zip(self.chunk_ids, (float(s) for s in scores)), key=lambda x: -x[1])
        # Solo coincidencias reales: un chunk con score 0 no comparte ningún término con la consulta,
        # y darle posición (en orden de corpus) le regalaría puntos RRF arbitrarios.
        return [(cid, score) for cid, score in ranked if score > 0]
