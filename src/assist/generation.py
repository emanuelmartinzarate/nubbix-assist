"""Consulta de punta a punta: retrieval híbrido -> respuesta con citas -> contrato JSON."""

import json
import re
import time
import unicodedata
from dataclasses import dataclass

from assist.cache import ResponseCache, cache_key
from assist.config import Settings
from assist.embeddings import get_embedder
from assist.index_store import open_index
from assist.metrics import append_metrics, new_request_id, utc_now_iso
from assist.models import AssistResponse, RelatedChunk, RetrievedChunk
from assist.pricing import estimate_cost
from assist.prompts import load_prompt, render
from assist.providers import get_provider, model_for
from assist.providers.base import LLMParams
from assist.providers.retry import call_with_backoff
from assist.retrieval import retrieve

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}
_CITATION = re.compile(r"\[\s*([^\[\]\s]+?\.md_\d+)\s*\]")


class EmptyQuestionError(ValueError):
    """La pregunta está vacía."""


class GenerationError(Exception):
    """El LLM no devolvió una respuesta válida después de los reintentos.

    `usage` lleva los tokens y el costo ya gastados, para que el tope de costo de los evals los cuente.
    """

    def __init__(self, message: str, usage: dict | None = None):
        super().__init__(message)
        self.usage = usage or {}


@dataclass
class AssistResult:
    response: AssistResponse
    retrieved: list[RetrievedChunk]
    refused: bool
    usage: dict


def extract_citations(answer: str) -> list[str]:
    return list(dict.fromkeys(_CITATION.findall(answer)))


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.split()).rstrip(" .")


def is_refusal(answer: str, refusal_text: str) -> bool:
    without_citations = _CITATION.sub("", answer)
    return _normalize(without_citations).startswith(_normalize(refusal_text))


def format_context(retrieved: list[RetrievedChunk]) -> str:
    return "\n\n".join(
        f"[{r.chunk.chunk_id}] ({r.chunk.source} › {r.chunk.section})\n{r.chunk.text}" for r in retrieved
    )


def _parse_answer(text: str) -> str:
    try:
        data = json.loads(text)
        answer = data["answer"]
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f'la salida no es un JSON {{"answer": "..."}} válido ({e})') from e
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("el campo answer está vacío")
    return answer.strip()


def _call_until_valid(provider, system, messages, params, settings, allowed, refusal_text, usage) -> str:
    error = None
    for _ in range(1 + settings.parse_max_retries):
        result = call_with_backoff(lambda: provider.complete(system, messages, params), settings.api_max_retries)
        usage["attempts"] += 1
        usage["input_tokens"] += result.input_tokens
        usage["output_tokens"] += result.output_tokens
        usage["llm_latency_s"] += result.latency_s
        usage["cost_usd"] += estimate_cost(params.model, result.input_tokens, result.output_tokens)
        try:
            answer = _parse_answer(result.text)
            unknown = [c for c in extract_citations(answer) if c not in allowed]
            if unknown and not is_refusal(answer, refusal_text):
                raise ValueError(
                    f"citaste identificadores que no están en el contexto: {', '.join(unknown)}. "
                    f"Usá solo: {', '.join(sorted(allowed))}"
                )
            return answer
        except ValueError as e:
            error = str(e)
            messages = [
                *messages,
                {"role": "assistant", "content": result.text},
                {"role": "user", "content": f"Tu respuesta no es válida: {error}. Corregila y devolvé solo el JSON."},
            ]
    raise GenerationError(f"respuesta inválida tras {usage['attempts']} intentos: {error}", usage)


def answer_question(
    question: str, settings: Settings, *, strategy: str | None = None, embedder_name: str | None = None,
    provider_name: str | None = None, mode: str = "hybrid", use_cache: bool | None = None,
) -> AssistResult:
    question = question.strip()
    if not question:
        raise EmptyQuestionError("la pregunta está vacía")
    strategy = strategy or settings.chunk_strategy
    embedder_name = embedder_name or settings.embedding_provider
    provider_name = provider_name or settings.llm_provider

    embedder = get_embedder(embedder_name, settings)
    index = open_index(strategy, embedder_name, settings.index_dir, embedder.model)
    t0 = time.perf_counter()
    retrieved = retrieve(question, index, embedder, mode=mode, top_k=settings.top_k, rrf_k=settings.rrf_k)
    retrieval_latency = round(time.perf_counter() - t0, 4)

    prompt = load_prompt(settings.answer_prompt)
    model = model_for(provider_name, settings)
    context = format_context(retrieved)
    system = prompt.system
    messages = [{"role": "user", "content": render(prompt.user_template, context=context, question=question)}]
    params = LLMParams(
        model=model, temperature=settings.temperature, max_tokens=settings.max_tokens,
        timeout_s=settings.request_timeout_s, json_schema=ANSWER_SCHEMA,
    )
    usage = {
        "provider": provider_name, "model": model, "attempts": 0, "input_tokens": 0, "output_tokens": 0,
        "cost_usd": 0.0, "llm_latency_s": 0.0, "retrieval_latency_s": retrieval_latency, "cache_hit": False,
    }
    record = {
        "request_id": new_request_id(), "ts": utc_now_iso(), "question": question, "strategy": strategy,
        "embedder": embedder_name, "embedding_model": embedder.model, "mode": mode, "prompt": prompt.version,
        "retrieved": [
            {"chunk_id": r.chunk.chunk_id, "score": r.score, "vector_rank": r.vector_rank,
             "lexical_rank": r.lexical_rank}
            for r in retrieved
        ],
    }

    allowed = {r.chunk.chunk_id for r in retrieved}
    cache = ResponseCache(settings.cache_dir, settings.cache_enabled, settings.cache_ttl_s)
    key = cache_key(
        provider_name, model, prompt.version, prompt.system, prompt.user_template, settings.temperature,
        settings.max_tokens, question, [(r.chunk.chunk_id, r.chunk.text) for r in retrieved],
    )
    read_cache = settings.cache_enabled if use_cache is None else use_cache
    cached = cache.get(key) if read_cache else None
    try:
        if cached is not None:
            answer = cached["answer"]
            usage["cache_hit"] = True
        else:
            provider = get_provider(provider_name, settings)
            answer = _call_until_valid(
                provider, system, messages, params, settings, allowed, prompt.refusal_text or "", usage
            )
            cache.set(key, {"answer": answer})
    except Exception as e:
        append_metrics({**record, **usage, "status": "error", "error": str(e)}, settings.metrics_path)
        raise

    refused = bool(prompt.refusal_text) and is_refusal(answer, prompt.refusal_text)
    by_id = {r.chunk.chunk_id: r for r in retrieved}
    cited = [] if refused else [c for c in extract_citations(answer) if c in by_id]
    response = AssistResponse(
        user_question=question,
        system_answer=prompt.refusal_text if refused else answer,
        chunks_related=[
            RelatedChunk(
                chunk_id=c, source=by_id[c].chunk.source, section=by_id[c].chunk.section,
                content=by_id[c].chunk.text, score=by_id[c].score,
            )
            for c in cited
        ],
    )
    usage["cost_usd"] = round(usage["cost_usd"], 8)
    usage["llm_latency_s"] = round(usage["llm_latency_s"], 4)
    append_metrics(
        {**record, **usage, "status": "ok", "refused": refused, "cited": cited}, settings.metrics_path
    )
    return AssistResult(response=response, retrieved=retrieved, refused=refused, usage=usage)
