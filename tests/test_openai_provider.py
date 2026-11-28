from types import SimpleNamespace

import httpx2
import openai
import pytest

from assist.providers.base import FatalProviderError, LLMParams, RefusalError, TransientProviderError
from assist.providers.openai_provider import OpenAIProvider

PARAMS = LLMParams(model="gpt-6-luna", temperature=0.0, max_tokens=600, timeout_s=30.0)
SCHEMA = {"type": "object", "properties": {"a": {"type": "integer"}}, "required": ["a"]}
REQUEST = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")


class FakeCompletions:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.last_kwargs = result, error, None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        if self.error:
            raise self.error
        return self.result


def _client(**kw):
    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(**kw)))


def _ok(content='{"a":1}', refusal=None):
    message = SimpleNamespace(content=content, refusal=refusal)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=7),
        model="gpt-6-luna",
    )


def _status_error(cls, code):
    return cls("boom", response=httpx2.Response(code, request=REQUEST), body=None)


def _complete(client, params=PARAMS):
    return OpenAIProvider("k", client=client).complete("sys", [{"role": "user", "content": "hola"}], params)


def test_complete_maps_text_and_usage():
    client = _client(result=_ok())
    r = _complete(client)
    assert r.text == '{"a":1}' and (r.input_tokens, r.output_tokens) == (12, 7) and r.model == "gpt-6-luna"
    kw = client.chat.completions.last_kwargs
    assert kw["messages"][0] == {"role": "system", "content": "sys"}
    assert kw["messages"][1] == {"role": "user", "content": "hola"}
    assert kw["max_completion_tokens"] == 600 and "temperature" not in kw


def test_json_schema_sent_as_response_format():
    client = _client(result=_ok())
    _complete(client, LLMParams(**{**PARAMS.__dict__, "json_schema": SCHEMA}))
    fmt = client.chat.completions.last_kwargs["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["schema"] == SCHEMA


@pytest.mark.parametrize(
    "error",
    [
        _status_error(openai.RateLimitError, 429),
        _status_error(openai.InternalServerError, 503),
        openai.APITimeoutError(request=REQUEST),
        openai.APIConnectionError(request=REQUEST),
    ],
    ids=["rate_limit", "5xx", "timeout", "connection"],
)
def test_transient_errors(error):
    with pytest.raises(TransientProviderError):
        _complete(_client(error=error))


def test_auth_error_is_fatal():
    with pytest.raises(FatalProviderError) as e:
        _complete(_client(error=_status_error(openai.AuthenticationError, 401)))
    assert not isinstance(e.value, TransientProviderError)


def test_refusal_raises_refusal_error():
    with pytest.raises(RefusalError):
        _complete(_client(result=_ok(content=None, refusal="no puedo")))
