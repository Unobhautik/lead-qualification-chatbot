"""LLM provider factory. Provider and model come from env vars, so switching
between Groq, Gemini, OpenAI, OpenRouter or a local Ollama model is config only."""
from __future__ import annotations

from functools import lru_cache

from langchain_core.language_models import BaseChatModel

from app.config import Settings, get_settings

# LLM_PROVIDER value -> LangChain provider id
_PROVIDERS = {
    "groq": "groq",
    "openai": "openai",
    "gemini": "google_genai",
    "google": "google_genai",
    "google_genai": "google_genai",
    "ollama": "ollama",
    "openrouter": "openai",  # OpenAI compatible API, needs LLM_BASE_URL
    "cerebras": "openai",
}
_DEFAULT_BASE_URLS = {"openrouter": "https://openrouter.ai/api/v1", "cerebras": "https://api.cerebras.ai/v1"}


def llm_enabled(settings: Settings | None = None) -> bool:
    s = settings or get_settings()
    if s.llm_provider.lower() in ("none", "off", "rules", ""):
        return False
    return bool(s.llm_api_key) or s.llm_provider.lower() == "ollama"


def make_llm(settings: Settings | None = None) -> BaseChatModel:
    from langchain.chat_models import init_chat_model

    s = settings or get_settings()
    name = s.llm_provider.lower()
    if name not in _PROVIDERS:
        raise ValueError(f"Unsupported LLM_PROVIDER '{s.llm_provider}'. Use one of: {', '.join(sorted(_PROVIDERS))}")
    kwargs: dict = {"temperature": s.llm_temperature, "max_retries": s.llm_max_retries}
    provider = _PROVIDERS[name]
    if provider == "google_genai":
        kwargs["google_api_key"] = s.llm_api_key
        kwargs["timeout"] = s.llm_timeout_s
    elif provider == "ollama":
        if s.llm_base_url:
            kwargs["base_url"] = s.llm_base_url
    else:
        kwargs["api_key"] = s.llm_api_key
        kwargs["timeout"] = s.llm_timeout_s
        base = s.llm_base_url or _DEFAULT_BASE_URLS.get(name)
        if base:
            kwargs["base_url"] = base
    if provider == "groq" and "gpt-oss" in s.llm_model:
        # reasoning models: the NLU task is simple, low effort keeps latency and tokens down
        kwargs["reasoning_effort"] = "low"
    return init_chat_model(s.llm_model, model_provider=provider, **kwargs)


@lru_cache
def get_llm() -> BaseChatModel | None:
    return make_llm() if llm_enabled() else None
