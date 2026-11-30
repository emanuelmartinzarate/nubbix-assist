import json

from ingest import ingest


def test_ingest_cli_builds_index(tmp_path, monkeypatch, fake_embedder, capsys):
    monkeypatch.setattr(ingest, "get_embedder", lambda name, settings: fake_embedder)
    code = ingest.main(["--strategy", "fixed", "--index-dir", str(tmp_path)])
    assert code == 0
    manifest = json.loads((tmp_path / "manifests" / "fixed__local.json").read_text(encoding="utf-8"))
    assert manifest["chunk_count"] >= 20 and manifest["strategy_params"] == {"size": 300, "overlap": 60}
    assert (tmp_path / "bm25" / "fixed__local.json").exists()
    assert "fixed__local" in capsys.readouterr().out


def test_ingest_cli_unknown_strategy_exit_2(tmp_path, capsys):
    assert ingest.main(["--strategy", "semantic", "--index-dir", str(tmp_path)]) == 2


def test_ingest_cli_config_error_exit_2(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    assert ingest.main(["--strategy", "headers", "--embedder", "openai", "--index-dir", str(tmp_path)]) == 2
    assert "OPENAI_API_KEY" in capsys.readouterr().err


def test_ingest_empty_corpus_exit_2(tmp_path, monkeypatch, fake_embedder, capsys):
    monkeypatch.setattr(ingest, "get_embedder", lambda name, settings: fake_embedder)
    monkeypatch.setenv("CORPUS_DIR", str(tmp_path / "vacio"))
    assert ingest.main(["--strategy", "headers", "--index-dir", str(tmp_path / "idx")]) == 2
    assert "corpus" in capsys.readouterr().err.lower()


def test_ingest_embedding_failure_exit_1(tmp_path, monkeypatch, capsys):
    from tests.conftest import FakeEmbedder

    class Boom(FakeEmbedder):
        def embed_documents(self, texts):
            raise RuntimeError("red caída")

    monkeypatch.setattr(ingest, "get_embedder", lambda name, settings: Boom())
    assert ingest.main(["--strategy", "headers", "--index-dir", str(tmp_path)]) == 1
    assert "red caída" in capsys.readouterr().err
