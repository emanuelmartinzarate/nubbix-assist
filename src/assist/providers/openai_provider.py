"""Adaptador de OpenAI (Chat Completions) sobre la interfaz LLMProvider."""

import time
from typing import Any

import openai

from assist.providers.base import (
    FatalProviderError,
    LLMParams,
    LLMResult,
    Message,
    RefusalError,
    TransientProviderError,
)


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, client: Any | None = None):
        # max_retries=0: los reintentos los maneja call_with_backoff, para no duplicarlos.
        self._client = client or openai.OpenAI(api_key=api_key, max_retries=0)

    def complete(self, system: str, messages: list[Message], params: LLMParams) -> LLMResult:
        # Modelo de razonamiento: no se envía temperature; effort bajo para controlar costo y latencia.
        kwargs: dict = dict(
            model=params.model,
            messages=[{"role": "system", "content": system}, *messages],
            max_completion_tokens=params.max_tokens,
            reasoning_effort="low",
            timeout=params.timeout_s,
        )
        if params.json_mode and params.json_schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "output", "schema": params.json_schema, "strict": True},
            }

        start = time.perf_counter()
        try:
            response = self._client.chat.completions.create(**kwargs)
        except (openai.RateLimitError, openai.InternalServerError) as e:
            raise TransientProviderError(f"openai {e.status_code}: {e.message}") from e
        except (openai.APITimeoutError, openai.APIConnectionError) as e:
            raise TransientProviderError(f"openai: {e.__class__.__name__}") from e
        except openai.APIStatusError as e:
            if e.status_code >= 500:
                raise TransientProviderError(f"openai {e.status_code}: {e.message}") from e
            raise FatalProviderError(f"openai {e.status_code}: {e.message}") from e
        latency = time.perf_counter() - start

        message = response.choices[0].message
        if getattr(message, "refusal", None):
            raise RefusalError(f"openai: el modelo rechazó la solicitud ({message.refusal})")
        return LLMResult(
            text=message.content or "",
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            latency_s=round(latency, 4),
            model=params.model,
        )
