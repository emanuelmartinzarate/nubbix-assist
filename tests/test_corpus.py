from pathlib import Path

from assist.corpus import Document, corpus_hash, load_corpus

CORPUS = Path("data/corpus")


def test_load_corpus_reads_three_documents():
    docs = load_corpus(CORPUS)
    assert [d.source for d in docs] == ["finance_processes.md", "hr_policies.md", "it_manual.md"]
    assert docs[1].title == "Políticas de Recursos Humanos - Nubbix"
    assert all(not d.title.startswith("#") for d in docs)


def test_corpus_hash_changes_with_content():
    docs = load_corpus(CORPUS)
    changed = [Document(docs[0].source, docs[0].title, docs[0].text + "x"), *docs[1:]]
    assert corpus_hash(docs) == corpus_hash(load_corpus(CORPUS))
    assert corpus_hash(changed) != corpus_hash(docs)
