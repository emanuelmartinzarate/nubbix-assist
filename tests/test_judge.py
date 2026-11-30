import json

import pytest

from assist.models import RelatedChunk
from evals.judge import Verdict, judge_groundedness
from tests.conftest import FakeProvider

CITED = [RelatedChunk(chunk_id="hr_policies.md_0", source="hr_policies.md", section="Licencias y Vacaciones",
                      content="14 días corridos por año. Se piden con 15 días de anticipación.", score=0.03)]
ANSWER = "Te corresponden 14 días [hr_policies.md_0] y se piden con 15 días de anticipación [hr_policies.md_0]."


def _claims(*flags):
    return json.dumps({"claims": [{"claim": f"c{i}", "supported": f} for i, f in enumerate(flags)]})


def test_judge_scores_fraction_of_supported_claims(settings_tmp):
    provider = FakeProvider([_claims(True, True, False)])
    verdict, usage = judge_groundedness(ANSWER, CITED, provider, settings_tmp)
    assert verdict.score == pytest.approx(0.667, abs=1e-3)
    assert verdict.grounded is False and len(verdict.claims) == 3
    assert usage["attempts"] == 1 and usage["cost_usd"] >= 0
    sent = provider.calls[0].messages[0]["content"]
    assert "hr_policies.md_0" in sent and "14 días corridos" in sent and ANSWER in sent
    assert provider.calls[0].params.json_schema is not None


def test_judge_all_supported_is_grounded(settings_tmp):
    verdict, _ = judge_groundedness(ANSWER, CITED, FakeProvider([_claims(True, True)]), settings_tmp)
    assert verdict.score == 1.0 and verdict.grounded is True


def test_answer_without_citations_skips_judge(settings_tmp):
    provider = FakeProvider([])
    verdict, usage = judge_groundedness("Son 14 días.", [], provider, settings_tmp)
    assert verdict == Verdict([], 0.0, False)
    assert provider.calls == [] and usage["attempts"] == 0


def test_judge_invalid_json_retries(settings_tmp):
    provider = FakeProvider(["no es json", json.dumps({"claims": []}), _claims(True)])
    verdict, usage = judge_groundedness(ANSWER, CITED, provider, settings_tmp)
    assert verdict.grounded is True and usage["attempts"] == 3
    assert "no es válida" in provider.calls[1].messages[-1]["content"]
