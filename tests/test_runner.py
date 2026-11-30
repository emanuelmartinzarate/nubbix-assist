import json

import pytest

from evals import runner


@pytest.fixture
def dataset(tmp_path):
    rows = [
        {"id": "q1", "question": "vacaciones portal People anticipación", "type": "direct", "sources": ["hr_policies.md"],
         "expected_answer": "x", "expected_chunks": {"headers": ["hr_policies.md_0"], "fixed": ["hr_policies.md_0"]},
         "out_of_scope": False},
        {"id": "q2", "question": "canal #it-ops robo", "type": "synonym", "sources": ["it_manual.md"],
         "expected_answer": "x", "expected_chunks": {"headers": ["it_manual.md_1"], "fixed": ["it_manual.md_2"]},
         "out_of_scope": False},
        {"id": "q3", "question": "gimnasio", "type": "out_of_scope", "sources": [], "expected_answer": "x",
         "expected_chunks": {"headers": [], "fixed": []}, "out_of_scope": True},
    ]
    path = tmp_path / "dataset.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    return path


def test_runner_retrieval_writes_json_and_md(built_index, dataset, tmp_path, monkeypatch):
    index_dir, emb = built_index
    monkeypatch.setattr(runner, "get_embedder", lambda name, s: emb)
    out = tmp_path / "results"
    code = runner.main(["retrieval", "--strategies", "headers", "--embedders", "local", "--dataset", str(dataset),
                        "--index-dir", str(index_dir), "--results-dir", str(out)])
    assert code == 0
    data = json.loads(next(out.glob("*_retrieval.json")).read_text(encoding="utf-8"))
    assert data["k"] == 5 and data["n_questions"] == 2  # sin la out_of_scope
    assert {(r["strategy"], r["embedder"], r["mode"]) for r in data["runs"]} == {
        ("headers", "local", m) for m in ("vector", "bm25", "hybrid")
    }
    hybrid = next(r for r in data["runs"] if r["mode"] == "hybrid")
    assert "recall@5" in hybrid["summary"]["overall"] and hybrid["rows"][0]["id"] == "q1"
    assert "headers__local" in data["manifests"]
    md = next(out.glob("*_retrieval.md")).read_text(encoding="utf-8")
    assert "recall@5" in md.lower() and "headers" in md


def test_runner_missing_index_exit_2(dataset, tmp_path, monkeypatch, fake_embedder, capsys):
    monkeypatch.setattr(runner, "get_embedder", lambda name, s: fake_embedder)
    code = runner.main(["retrieval", "--strategies", "fixed", "--embedders", "local", "--dataset", str(dataset),
                        "--index-dir", str(tmp_path / "nada"), "--results-dir", str(tmp_path / "r")])
    assert code == 2 and "python -m ingest.ingest --strategy fixed" in capsys.readouterr().err


def _fake_answer_factory(cost=0.4):
    from assist.generation import AssistResult
    from assist.models import AssistResponse, RelatedChunk

    calls = []

    def fake_answer(question, settings, **kw):
        calls.append((question, kw))
        chunk = RelatedChunk(chunk_id="hr_policies.md_0", source="hr_policies.md", section="s", content="c",
                             score=0.03)
        resp = AssistResponse(user_question=question, system_answer="Dato [hr_policies.md_0].",
                              chunks_related=[chunk])
        return AssistResult(response=resp, retrieved=[], refused=False,
                            usage={"cost_usd": cost, "llm_latency_s": 0.5, "retrieval_latency_s": 0.1,
                                   "cache_hit": False, "attempts": 1})

    return fake_answer, calls


def test_runner_rejects_same_judge_and_generator(dataset, tmp_path, capsys):
    code = runner.main(["generation", "--provider", "openai", "--judge", "openai", "--dataset", str(dataset),
                        "--results-dir", str(tmp_path / "r")])
    assert code == 2 and "juez" in capsys.readouterr().err


def test_cost_budget_stops_and_marks_partial(dataset, tmp_path, monkeypatch):
    from evals.judge import Verdict

    fake_answer, calls = _fake_answer_factory(cost=0.4)
    monkeypatch.setattr(runner, "answer_question", fake_answer)
    monkeypatch.setattr(runner, "get_provider", lambda name, s: object())
    monkeypatch.setattr(runner, "judge_groundedness",
                        lambda answer, cited, provider, settings, **kw: (Verdict([{"claim": "x", "supported": True}],
                                                                                 1.0, True), {"cost_usd": 0.2}))
    out = tmp_path / "r"
    code = runner.main(["generation", "--strategies", "headers", "fixed", "--provider", "anthropic", "--judge",
                        "openai", "--dataset", str(dataset), "--results-dir", str(out), "--max-cost", "1.0",
                        "--index-dir", str(tmp_path)])
    assert code == 0
    data = json.loads(next(out.glob("*_generation.json")).read_text(encoding="utf-8"))
    assert data["partial"] is True
    assert len(calls) == 2  # 0.6 por pregunta: tras la segunda se pasa de 1.0 y corta
    done = [r for run in data["runs"] for r in run["rows"]]
    assert len(done) == 2 and data["cost_usd"] == pytest.approx(1.2)
    assert "parcial" in next(out.glob("*_generation.md")).read_text(encoding="utf-8").lower()
