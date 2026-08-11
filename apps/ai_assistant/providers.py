"""Stable provider boundary for future Ollama or Groq integration."""
from dataclasses import dataclass
from django.conf import settings


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    model: str
    endpoint: str = ''
    configured: bool = False


def current_provider():
    name = settings.AI_PROVIDER
    if name == 'OLLAMA':
        return ProviderConfig(name, settings.AI_MODEL, settings.OLLAMA_BASE_URL, bool(settings.AI_MODEL))
    if name == 'GROQ':
        return ProviderConfig(name, settings.AI_MODEL, configured=bool(settings.AI_MODEL and settings.GROQ_API_KEY))
    return ProviderConfig('LOCAL', 'explainable-rules-v1', configured=True)
