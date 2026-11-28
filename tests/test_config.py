from pathlib import Path

import pytest

from assist.config import ConfigError, load_settings

ENV_VARS = [
    "LLM_PROVIDER", "JUDGE_PROVIDER", "TEMPERATURE", "CACHE_ENABLED", "MAX_TOKENS", "EVAL_MAX_COST_USD",
    "CACHE_TTL_S", "EMBEDDING_PROVIDER", "CHUNK_STRATEGY", "FIXED_CHUNK_SIZE", "FIXED_CHUNK_OVERLAP",
    "HEADERS_MAX_CHARS", "TOP_K", "RRF_K", "INDEX_DIR", "CORPUS_DIR", "ANSWER_PROMPT", "JUDGE_PROMPT",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def test_defaults_match_spec():
    s = load_settings(env_file=None)
    assert s.llm_provider == "anthropic" and s.judge_provider == "openai"
    assert s.embedding_provider == "local" and s.chunk_strategy == "headers"
    assert (s.fixed_chunk_size, s.fixed_chunk_overlap, s.headers_max_chars) == (300, 60, 1200)
    assert (s.top_k, s.rrf_k) == (5, 60)
    assert s.corpus_dir == Path("data/corpus") and s.index_dir == Path("data/index")
    assert (s.answer_prompt, s.judge_prompt) == ("answer_v1", "judge_v1")
    assert s.eval_max_cost_usd == 1.0 and s.temperature == 0.0


def test_no_gemini_or_guardrail_settings():
    s = load_settings(env_file=None)
    for gone in ("gemini_api_key", "gemini_model", "guardrails_enabled", "moderation_enabled", "max_query_chars"):
        assert not hasattr(s, gone)


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("TEMPERATURE", "0.2")
    monkeypatch.setenv("CACHE_ENABLED", "false")
    monkeypatch.setenv("TOP_K", "3")
    s = load_settings(env_file=None)
    assert s.temperature == 0.2 and s.cache_enabled is False and s.top_k == 3


def test_invalid_number_raises_config_error(monkeypatch):
    monkeypatch.setenv("MAX_TOKENS", "mucho")
    with pytest.raises(ConfigError):
        load_settings(env_file=None)


def test_cache_never_expires_by_default():
    assert load_settings(env_file=None).cache_ttl_s == 0
