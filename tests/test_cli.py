import dataclasses
import json

from assist import cli, generation
from assist.models import AssistResponse
from tests.conftest import FakeProvider


def _setup(monkeypatch, settings, emb, responses):
    monkeypatch.setattr(cli, "load_settings", lambda *a, **k: settings)
    monkeypatch.setattr(generation, "get_embedder", lambda name, s: emb)
    monkeypatch.setattr(generation, "get_provider", lambda name, s: FakeProvider(responses))


def test_cli_prints_only_contract_json(built_index, settings_tmp, monkeypatch, capsys):
    index_dir, emb = built_index
    settings = dataclasses.replace(settings_tmp, index_dir=index_dir)
    _setup(monkeypatch, settings, emb, [json.dumps({"answer": "Sin datos."})])
    assert cli.main(["¿vacaciones?", "--verbose"]) == 0
    out, err = capsys.readouterr()
    parsed = AssistResponse.model_validate_json(out)
    assert parsed.user_question == "¿vacaciones?"
    assert "vector_rank" in err or "vector" in err


def test_cli_missing_index_exit_2_with_message(settings_tmp, tmp_path, monkeypatch, capsys, fake_embedder):
    settings = dataclasses.replace(settings_tmp, index_dir=tmp_path / "vacio")
    _setup(monkeypatch, settings, fake_embedder, [])
    assert cli.main(["hola"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and "python -m ingest.ingest --strategy headers" in err and "Traceback" not in err


def test_cli_empty_question_exit_2(settings_tmp, monkeypatch, capsys, fake_embedder):
    _setup(monkeypatch, settings_tmp, fake_embedder, [])
    assert cli.main(["  "]) == 2
    assert capsys.readouterr().out == ""


def test_cli_generation_failure_exit_1(built_index, settings_tmp, monkeypatch, capsys):
    index_dir, emb = built_index
    settings = dataclasses.replace(settings_tmp, index_dir=index_dir, parse_max_retries=0)
    _setup(monkeypatch, settings, emb, ["no es json"])
    assert cli.main(["vacaciones"]) == 1
    assert capsys.readouterr().out == ""
