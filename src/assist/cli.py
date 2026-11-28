"""CLI de consulta: imprime por stdout solo el JSON del contrato; diagnóstico y errores a stderr.

Códigos de salida: 0 ok · 1 falla del proveedor o respuesta inválida · 2 uso, configuración o índice.
"""

import argparse
import json
import sys

from assist.config import ConfigError, load_settings
from assist.generation import EmptyQuestionError, GenerationError, answer_question
from assist.index_store import IndexMismatchError, IndexNotFoundError
from assist.prompts import PromptNotFoundError
from assist.providers.base import ProviderError
from assist.retrieval import MODES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nubbix Assist: preguntas sobre la documentación interna.")
    parser.add_argument("question", help="pregunta en texto libre")
    parser.add_argument("--strategy", default=None, help="estrategia de chunking (headers, fixed)")
    parser.add_argument("--embedder", default=None, help="modelo de embeddings (local, openai)")
    parser.add_argument("--provider", default=None, help="LLM que genera la respuesta (anthropic, openai)")
    parser.add_argument("--mode", default="hybrid", choices=MODES, help="modo de búsqueda")
    parser.add_argument("--no-cache", action="store_true", help="no leer la caché de respuestas")
    parser.add_argument("--verbose", action="store_true", help="chunks recuperados, tokens, costo y latencia a stderr")
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
        result = answer_question(
            args.question, settings, strategy=args.strategy, embedder_name=args.embedder,
            provider_name=args.provider, mode=args.mode, use_cache=False if args.no_cache else None,
        )
    except (EmptyQuestionError, ConfigError, IndexNotFoundError, IndexMismatchError, PromptNotFoundError,
            ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except (GenerationError, ProviderError) as e:
        print(f"error al generar la respuesta: {e}", file=sys.stderr)
        return 1

    print(json.dumps(result.response.model_dump(), ensure_ascii=False, indent=2))
    if args.verbose:
        print("chunks recuperados (top_k):", file=sys.stderr)
        for r in result.retrieved:
            print(
                f"  {r.chunk.chunk_id:<24} score={r.score:<10} vector_rank={r.vector_rank} "
                f"lexical_rank={r.lexical_rank}  {r.chunk.section}",
                file=sys.stderr,
            )
        u = result.usage
        print(
            f"{u['provider']}/{u['model']} · tokens {u['input_tokens']}+{u['output_tokens']} · "
            f"USD {u['cost_usd']:.6f} · LLM {u['llm_latency_s']}s · retrieval {u['retrieval_latency_s']}s · "
            f"caché {'sí' if u['cache_hit'] else 'no'} · rechazo {'sí' if result.refused else 'no'}",
            file=sys.stderr,
        )
    return 0
