import dataclasses
import json

import pytest

from assist import generation
from assist.generation import (
    EmptyQuestionError, GenerationError, answer_question, extract_citations, is_refusal,
)
from assist.models import AssistResponse
from tests.conftest import FakeProvider, last_metric

REFUSAL = "No encontré esta información en la documentación oficial de Nubbix."


def _answer(text):
    return json.dumps({"answer": text}, ensure_ascii=False)


@pytest.fixture
def env(built_index, settings_tmp, monkeypatch):
    index_dir, emb = built_index
    settings = dataclasses.replace(settings_tmp, index_dir=index_dir)
    monkeypatch.setattr(generation, "get_embedder", lambda name, s: emb)
    holder = {}

    def use(*responses):
        holder["p"] = FakeProvider(list(responses))
        monkeypatch.setattr(generation, "get_provider", lambda name, s: holder["p"])
        return holder["p"]

    return settings, emb, use


def _ids(settings, emb, q="vacaciones portal de People anticipación"):
    from assist.index_store import open_index
    from assist.retrieval import retrieve

    idx = open_index("headers", "local", settings.index_dir, emb.model)
    return [r.chunk.chunk_id for r in retrieve(q, idx, emb, top_k=settings.top_k)]


def test_extract_citations_dedups_and_tolerates_spaces():
    text = "A [hr_policies.md_0]. B [ hr_policies.md_0 ] y [it_manual.md_3] [nota]"
    assert extract_citations(text) == ["hr_policies.md_0", "it_manual.md_3"]


@pytest.mark.parametrize(
    "text",
    [
        REFUSAL,
        "no encontré esta información en la documentación oficial de nubbix",
        "  No encontré   esta información en la documentación oficial de Nubbix.  ",
        REFUSAL + " [hr_policies.md_0]",
    ],
)
def test_is_refusal_variants(text):
    assert is_refusal(text, REFUSAL)


def test_is_refusal_rejects_real_answer():
    assert not is_refusal("Son 14 días corridos [hr_policies.md_0].", REFUSAL)


def test_chunks_related_are_cited_chunks_in_order(env):
    settings, emb, use = env
    ids = _ids(settings, emb)
    use(_answer(f"Primero [{ids[1]}], después [{ids[0]}] y otra vez [{ids[1]}]."))
    result = answer_question("vacaciones portal de People anticipación", settings)
    assert isinstance(result.response, AssistResponse)
    assert [c.chunk_id for c in result.response.chunks_related] == [ids[1], ids[0]]
    first = result.response.chunks_related[0]
    retrieved = {r.chunk.chunk_id: r for r in result.retrieved}
    assert first.content == retrieved[ids[1]].chunk.text and first.score == retrieved[ids[1]].score
    assert first.source.endswith(".md") and first.section
    assert len(result.retrieved) == 5 and result.refused is False


def test_unknown_citation_triggers_retry_then_succeeds(env):
    settings, emb, use = env
    ids = _ids(settings, emb)
    provider = use(_answer("Dato [foo.md_9]."), _answer(f"Dato [{ids[0]}]."))
    result = answer_question("vacaciones portal de People anticipación", settings)
    assert len(provider.calls) == 2 and "foo.md_9" in provider.calls[1].messages[-1]["content"]
    assert [c.chunk_id for c in result.response.chunks_related] == [ids[0]]


def test_unknown_citation_exhausts_retries_raises_generation_error(env):
    settings, _, use = env
    use(*[_answer("Dato [foo.md_9].")] * (settings.parse_max_retries + 1))
    with pytest.raises(GenerationError):
        answer_question("vacaciones", settings)
    assert last_metric(settings)["status"] == "error"


def test_invalid_json_retries(env):
    settings, emb, use = env
    ids = _ids(settings, emb)
    provider = use("no es json", _answer(f"Ok [{ids[0]}]."))
    answer_question("vacaciones portal de People anticipación", settings)
    assert len(provider.calls) == 2


def test_refusal_variants_yield_empty_chunks(env):
    settings, emb, use = env
    ids = _ids(settings, emb, "estacionamiento")
    use(_answer(f"no encontré esta información en la documentación oficial de nubbix [{ids[0]}]"))
    result = answer_question("estacionamiento", settings)
    assert result.refused and result.response.chunks_related == []
    assert result.response.system_answer == REFUSAL


def test_answer_without_citations_is_returned_not_retried(env):
    settings, _, use = env
    provider = use(_answer("Son 14 días."))
    result = answer_question("vacaciones", settings)
    assert len(provider.calls) == 1 and result.response.chunks_related == [] and not result.refused


def test_empty_question_raises_before_any_call(env, monkeypatch):
    settings, emb, use = env
    provider = use()
    monkeypatch.setattr(generation, "get_embedder", lambda *a: pytest.fail("no debe cargar el embedder"))
    with pytest.raises(EmptyQuestionError):
        answer_question("   ", settings)
    assert provider.calls == []


def test_cache_hit_skips_provider_and_key_includes_context(env, monkeypatch):
    settings, emb, use = env
    ids = _ids(settings, emb)
    use(_answer(f"Ok [{ids[0]}]."))
    q = "vacaciones portal de People anticipación"
    answer_question(q, settings)
    provider = use()
    again = answer_question(q, settings)
    assert provider.calls == [] and again.usage["cache_hit"] is True
    other_top_k = dataclasses.replace(settings, top_k=4)  # otro contexto -> otra clave
    use(_answer(f"Ok [{ids[0]}]."))
    assert answer_question(q, other_top_k).usage["cache_hit"] is False


def test_metrics_record_written(env):
    settings, emb, use = env
    ids = _ids(settings, emb)
    use(_answer(f"Ok [{ids[0]}]."))
    answer_question("vacaciones portal de People anticipación", settings)
    m = last_metric(settings)
    assert m["status"] == "ok" and m["strategy"] == "headers" and m["embedder"] == "local" and m["mode"] == "hybrid"
    assert m["retrieved"][0]["chunk_id"] == ids[0] and "vector_rank" in m["retrieved"][0]
    assert m["cited"] == [ids[0]] and m["input_tokens"] == 100 and m["cost_usd"] > 0
    assert m["retrieval_latency_s"] >= 0 and m["llm_latency_s"] >= 0
