"""Configuración de Nubbix Assist, cargada desde .env y variables de entorno."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(Exception):
    """Configuración inválida o incompleta (variable faltante o mal formada)."""


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    judge_provider: str
    anthropic_api_key: str | None
    anthropic_model: str
    openai_api_key: str | None
    openai_model: str
    embedding_provider: str
    local_embedding_model: str
    openai_embedding_model: str
    chunk_strategy: str
    fixed_chunk_size: int
    fixed_chunk_overlap: int
    headers_max_chars: int
    top_k: int
    rrf_k: int
    corpus_dir: Path
    index_dir: Path
    answer_prompt: str
    judge_prompt: str
    temperature: float
    max_tokens: int
    parse_max_retries: int
    api_max_retries: int
    request_timeout_s: float
    metrics_path: Path
    cache_dir: Path
    cache_enabled: bool
    cache_ttl_s: int
    eval_max_cost_usd: float
    eval_concurrency: int


_TRUE = {"true", "1", "yes", "y", "on"}
_FALSE = {"false", "0", "no", "n", "off"}


def _str(name: str, default: str | None) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or default


def _bool(name: str, default: bool) -> bool:
    raw = _str(name, None)
    if raw is None:
        return default
    if raw.lower() in _TRUE:
        return True
    if raw.lower() in _FALSE:
        return False
    raise ConfigError(f"{name} debe ser true/false, se recibió {raw!r}")


def _num(name: str, default, cast):
    raw = _str(name, None)
    if raw is None:
        return default
    try:
        return cast(raw)
    except ValueError as e:
        raise ConfigError(f"{name} debe ser numérico, se recibió {raw!r}") from e


def load_settings(env_file: str | None = ".env") -> Settings:
    if env_file:
        load_dotenv(env_file, override=False)
    return Settings(
        llm_provider=_str("LLM_PROVIDER", "anthropic").lower(),
        judge_provider=_str("JUDGE_PROVIDER", "openai").lower(),
        anthropic_api_key=_str("ANTHROPIC_API_KEY", None),
        anthropic_model=_str("ANTHROPIC_MODEL", "claude-haiku-5-5"),
        openai_api_key=_str("OPENAI_API_KEY", None),
        openai_model=_str("OPENAI_MODEL", "gpt-6-luna"),
        embedding_provider=_str("EMBEDDING_PROVIDER", "local").lower(),
        local_embedding_model=_str("LOCAL_EMBEDDING_MODEL", "intfloat/multilingual-e5-small"),
        openai_embedding_model=_str("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        chunk_strategy=_str("CHUNK_STRATEGY", "headers").lower(),
        fixed_chunk_size=_num("FIXED_CHUNK_SIZE", 300, int),
        fixed_chunk_overlap=_num("FIXED_CHUNK_OVERLAP", 60, int),
        headers_max_chars=_num("HEADERS_MAX_CHARS", 1200, int),
        top_k=_num("TOP_K", 5, int),
        rrf_k=_num("RRF_K", 60, int),
        corpus_dir=Path(_str("CORPUS_DIR", "data/corpus")),
        index_dir=Path(_str("INDEX_DIR", "data/index")),
        answer_prompt=_str("ANSWER_PROMPT", "answer_v1"),
        judge_prompt=_str("JUDGE_PROMPT", "judge_v2"),
        temperature=_num("TEMPERATURE", 0.0, float),
        max_tokens=_num("MAX_TOKENS", 800, int),
        parse_max_retries=_num("PARSE_MAX_RETRIES", 2, int),
        api_max_retries=_num("API_MAX_RETRIES", 3, int),
        request_timeout_s=_num("REQUEST_TIMEOUT_S", 30.0, float),
        metrics_path=Path(_str("METRICS_PATH", "data/metrics.jsonl")),
        cache_dir=Path(_str("CACHE_DIR", "data/cache")),
        cache_enabled=_bool("CACHE_ENABLED", True),
        cache_ttl_s=_num("CACHE_TTL_S", 0, int),
        eval_max_cost_usd=_num("EVAL_MAX_COST_USD", 1.0, float),
        eval_concurrency=_num("EVAL_CONCURRENCY", 1, int),
    )
