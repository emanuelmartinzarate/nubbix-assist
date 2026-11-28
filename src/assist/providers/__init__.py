"""Registro de proveedores: elige el adaptador por nombre y valida sus credenciales."""

from assist.config import ConfigError, Settings
from assist.providers.base import LLMProvider

PROVIDERS = ("anthropic", "openai")


def _unknown(name: str) -> ConfigError:
    return ConfigError(f"proveedor desconocido: {name!r} (opciones: {', '.join(PROVIDERS)})")


def model_for(name: str, settings: Settings) -> str:
    if name == "anthropic":
        return settings.anthropic_model
    if name == "openai":
        return settings.openai_model
    raise _unknown(name)


def get_provider(name: str, settings: Settings) -> LLMProvider:
    if name == "anthropic":
        if not settings.anthropic_api_key:
            raise ConfigError("Falta ANTHROPIC_API_KEY (cargala en .env o en el entorno)")
        from assist.providers.anthropic_provider import AnthropicProvider

        return AnthropicProvider(settings.anthropic_api_key)
    if name == "openai":
        if not settings.openai_api_key:
            raise ConfigError("Falta OPENAI_API_KEY (cargala en .env o en el entorno)")
        from assist.providers.openai_provider import OpenAIProvider

        return OpenAIProvider(settings.openai_api_key)
    raise _unknown(name)
