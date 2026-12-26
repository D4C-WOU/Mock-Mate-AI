from __future__ import annotations

from app.ai.llm.base import LLMConfigurationError, LLMProvider
from app.ai.llm.providers.gemini import GeminiLLMProvider
from app.core.config import Settings, settings


def create_llm_provider(cfg: Settings | None = None) -> LLMProvider:
    """Centralized LLM provider factory driven by environment configuration."""
    active_settings = cfg or settings
    provider = active_settings.llm_provider.strip().lower()

    if provider == "gemini":
        return GeminiLLMProvider(
            api_key=active_settings.gemini_api_key,
            model_name=active_settings.gemini_model,
            timeout_seconds=active_settings.llm_timeout_seconds,
            max_retries=active_settings.llm_max_retries,
            input_price_per_1m_tokens=active_settings.llm_input_price_per_1m_tokens,
            output_price_per_1m_tokens=active_settings.llm_output_price_per_1m_tokens,
        )

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER: {active_settings.llm_provider!r}. Supported: 'gemini'.",
        provider=provider,
    )
