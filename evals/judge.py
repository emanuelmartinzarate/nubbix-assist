"""Juez de groundedness: un LLM de otro proveedor verifica cada afirmación contra los chunks citados."""

import json
from dataclasses import dataclass

from assist.cache import ResponseCache, cache_key
from assist.config import Settings
from assist.models import RelatedChunk
from assist.pricing import estimate_cost
from assist.prompts import load_prompt, render
from assist.providers import model_for
from assist.providers.base import LLMParams
from assist.providers.retry import call_with_backoff

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"claim": {"type": "string"}, "supported": {"type": "boolean"}},
                "required": ["claim", "supported"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["claims"],
    "additionalProperties": False,
}


class JudgeError(Exception):
    """El juez no devolvió un veredicto válido después de los reintentos (`usage`: lo ya gastado)."""

    def __init__(self, message: str, usage: dict | None = None):
        super().__init__(message)
        self.usage = usage or {}


@dataclass
class Verdict:
    claims: list[dict]
    score: float
    grounded: bool


def _parse(text: str) -> list[dict]:
    try:
        claims = json.loads(text)["claims"]
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f'la salida no es un JSON {{"claims": [...]}} válido ({e})') from e
    if not isinstance(claims, list) or not claims:
        raise ValueError("la lista claims está vacía; descomponé la respuesta en al menos una afirmación")
    for c in claims:
        if not isinstance(c, dict) or not isinstance(c.get("claim"), str) or not isinstance(c.get("supported"), bool):
            raise ValueError('cada afirmación debe ser {"claim": str, "supported": bool}')
    return [{"claim": c["claim"], "supported": c["supported"]} for c in claims]


def _verdict(claims: list[dict]) -> Verdict:
    supported = sum(c["supported"] for c in claims)
    return Verdict(claims, round(supported / len(claims), 4), supported == len(claims))


def judge_groundedness(
    answer: str, cited: list[RelatedChunk], provider, settings: Settings, *, model: str | None = None,
    use_cache: bool | None = None,
) -> tuple[Verdict, dict]:
    model = model or model_for(settings.judge_provider, settings)
    usage = {"judge_model": model, "attempts": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
             "latency_s": 0.0, "cache_hit": False}
    if not cited:
        return Verdict([], 0.0, False), usage

    prompt = load_prompt(settings.judge_prompt)
    chunks = "\n\n".join(f"[{c.chunk_id}] ({c.source} › {c.section})\n{c.content}" for c in cited)
    messages = [{"role": "user", "content": render(prompt.user_template, chunks=chunks, answer=answer)}]
    params = LLMParams(model=model, temperature=settings.temperature, max_tokens=settings.max_tokens,
                       timeout_s=settings.request_timeout_s, json_schema=JUDGE_SCHEMA)

    cache = ResponseCache(settings.cache_dir, settings.cache_enabled, settings.cache_ttl_s)
    key = cache_key("judge", model, prompt.version, prompt.system, prompt.user_template, settings.temperature,
                    answer, [(c.chunk_id, c.content) for c in cited])
    read_cache = settings.cache_enabled if use_cache is None else use_cache
    cached = cache.get(key) if read_cache else None
    if cached is not None:
        usage["cache_hit"] = True
        return _verdict(cached["claims"]), usage

    error = None
    for _ in range(1 + settings.parse_max_retries):
        result = call_with_backoff(lambda: provider.complete(prompt.system, messages, params),
                                   settings.api_max_retries)
        usage["attempts"] += 1
        usage["input_tokens"] += result.input_tokens
        usage["output_tokens"] += result.output_tokens
        usage["latency_s"] += result.latency_s
        usage["cost_usd"] += estimate_cost(model, result.input_tokens, result.output_tokens)
        try:
            claims = _parse(result.text)
        except ValueError as e:
            error = str(e)
            messages = [
                *messages,
                {"role": "assistant", "content": result.text},
                {"role": "user", "content": f"Tu respuesta no es válida: {error}. Corregila y devolvé solo el JSON."},
            ]
            continue
        cache.set(key, {"claims": claims})
        usage["cost_usd"] = round(usage["cost_usd"], 8)
        return _verdict(claims), usage
    raise JudgeError(f"veredicto inválido tras {usage['attempts']} intentos: {error}", usage)
