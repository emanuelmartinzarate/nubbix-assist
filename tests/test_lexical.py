from pathlib import Path

import pytest

from assist.corpus import load_corpus
from assist.lexical import LexicalIndex, tokenize
from ingest.chunking import chunk_corpus


@pytest.fixture(scope="module")
def chunks():
    from assist.config import load_settings

    return chunk_corpus(load_corpus(Path("data/corpus")), "headers", load_settings(env_file=None))


def test_tokenize_normalizes_case_accents_and_stems():
    assert tokenize("Vacaciones") == tokenize("vacaciónes")
    assert tokenize("reintegros") == tokenize("reintegro")


def test_tokenize_keeps_exact_terms():
    assert tokenize("#it-ops") == tokenize("it-ops")
    number = tokenize("45000")
    assert len(number) == 1
    assert number[0] in tokenize("$45,000 ARS") and number == tokenize("45.000")


def test_search_exact_term_ranks_right_chunk_first(chunks):
    index = LexicalIndex.build(chunks)
    top = index.search("canal #it-ops")[0][0]
    by_id = {c.chunk_id: c for c in chunks}
    assert by_id[top].source == "it_manual.md" and by_id[top].section == "Equipos de Trabajo y Hardware"
    assert by_id[index.search("ExpenseHub")[0][0]].source == "finance_processes.md"


def test_search_returns_only_real_matches_sorted(chunks):
    results = LexicalIndex.build(chunks).search("vacaciones")
    assert 0 < len(results) < len(chunks)
    scores = [s for _, s in results]
    assert scores == sorted(scores, reverse=True) and all(s > 0 for s in scores)


def test_save_load_roundtrip_same_ranking(chunks, tmp_path):
    index = LexicalIndex.build(chunks)
    path = tmp_path / "bm25" / "headers.json"
    index.save(path)
    loaded = LexicalIndex.load(path)
    assert loaded.search("reintegro de viáticos") == index.search("reintegro de viáticos")
    import json

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["params"]["tokenizer"] == "lower+unaccent+snowball_es" and len(data["chunk_ids"]) == 18
