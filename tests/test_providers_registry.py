import pytest

from assist.config import ConfigError
from assist.providers import get_provider, model_for


def test_model_for_anthropic(settings_tmp):
    assert model_for("anthropic", settings_tmp) == settings_tmp.anthropic_model


def test_unknown_provider_lists_options(settings_tmp):
    with pytest.raises(ConfigError, match="anthropic, openai"):
        get_provider("gemini", settings_tmp)
