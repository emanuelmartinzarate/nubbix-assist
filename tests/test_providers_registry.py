import pytest

from assist.config import ConfigError
from assist.providers import get_provider, model_for


def test_model_for_anthropic(settings_tmp):
    assert model_for("anthropic", settings_tmp) == settings_tmp.anthropic_model


def test_unknown_provider_lists_options(settings_tmp):
    with pytest.raises(ConfigError, match="anthropic, openai"):
        get_provider("gemini", settings_tmp)


def test_model_for_openai(settings_tmp):
    assert model_for("openai", settings_tmp) == settings_tmp.openai_model == "gpt-6-luna"


def test_get_provider_openai_requires_key(settings_tmp):
    import dataclasses

    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        get_provider("openai", dataclasses.replace(settings_tmp, openai_api_key=None))


def test_get_provider_openai_built_with_key(settings_tmp):
    import dataclasses

    assert get_provider("openai", dataclasses.replace(settings_tmp, openai_api_key="k")).name == "openai"


def test_model_without_price_is_config_error(settings_tmp):
    import dataclasses

    from assist.config import ConfigError
    from assist.providers import model_for

    s = dataclasses.replace(settings_tmp, anthropic_model="modelo-sin-precio")
    with pytest.raises(ConfigError, match="pricing.yaml"):
        model_for("anthropic", s)
