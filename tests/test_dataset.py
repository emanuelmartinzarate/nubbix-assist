import json
from collections import Counter
from pathlib import Path

import pytest

from assist.config import load_settings
from assist.corpus import load_corpus
from ingest.chunking import STRATEGIES, chunk_corpus

DATASET = Path("evals/dataset.jsonl")
TYPES = {"direct": 8, "synonym": 7, "cross_doc": 6, "distractor": 5, "out_of_scope": 6}


@pytest.fixture(scope="module")
def rows():
    return [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture(scope="module")
def chunk_ids():
    settings = load_settings(env_file=None)
    docs = load_corpus(settings.corpus_dir)
    return {s: {c.chunk_id for c in chunk_corpus(docs, s, settings)} for s in STRATEGIES}


def test_size_ids_and_type_counts(rows):
    assert len(rows) == 32
    assert len({r["id"] for r in rows}) == 32
    assert Counter(r["type"] for r in rows) == TYPES


def test_fields(rows):
    keys = {"id", "question", "type", "sources", "expected_answer", "expected_chunks", "out_of_scope"}
    for r in rows:
        assert set(r) == keys and r["question"].strip() and r["expected_answer"].strip()
        assert set(r["expected_chunks"]) == set(STRATEGIES)


def test_out_of_scope_consistency(rows):
    for r in rows:
        oos = r["type"] == "out_of_scope"
        assert r["out_of_scope"] is oos
        for strategy in STRATEGIES:
            assert (len(r["expected_chunks"][strategy]) == 0) is oos, r["id"]


def test_expected_chunks_exist_with_current_params(rows, chunk_ids):
    for r in rows:
        for strategy, ids in r["expected_chunks"].items():
            assert set(ids) <= chunk_ids[strategy], (r["id"], strategy, set(ids) - chunk_ids[strategy])
            assert all(i.split(".md_")[0] + ".md" in r["sources"] for i in ids), r["id"]


def test_cross_doc_have_two_sources(rows):
    for r in rows:
        if r["type"] == "cross_doc":
            assert len(set(r["sources"])) >= 2, r["id"]


def test_covers_three_documents(rows):
    sources = {s for r in rows for s in r["sources"]}
    assert sources == {"hr_policies.md", "it_manual.md", "finance_processes.md"}


def test_expected_chunks_fit_in_top_k(rows):
    k = load_settings(env_file=None).top_k
    for r in rows:
        for ids in r["expected_chunks"].values():
            assert len(ids) <= k, r["id"]
