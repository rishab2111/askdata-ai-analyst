from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMProvider


def get_provider(settings: Settings) -> LLMProvider:
    if settings.provider == "ollama":
        from app.llm.ollama_provider import OllamaProvider
        return OllamaProvider(settings.model, host=settings.ollama_host)
    if settings.provider == "anthropic":
        from app.llm.anthropic_provider import AnthropicProvider
        return AnthropicProvider(settings.model)
    raise ValueError(f"Unknown LLM_PROVIDER '{settings.provider}' (use 'ollama' or 'anthropic')")
