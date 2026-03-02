"""
LLM Factory - Shared LLM instance creation.

Centralized LLM factory for all stage agents.
Supports: OpenAI, Claude (Anthropic), Gemini (Google)
"""

import os
from typing import Optional, Any

from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.language_models import BaseChatModel

from core.config import settings


def get_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.7,
    **kwargs: Any
) -> BaseChatModel:
    """
    Get LangChain LLM instance.

    Args:
        provider: LLM provider (openai, claude, gemini)
        model: Model name (defaults per provider)
        temperature: Sampling temperature (0.0 - 1.0)
        **kwargs: Additional config (api_key, etc.)

    Returns:
        LangChain BaseChatModel instance

    Examples:
        # Use defaults from settings
        llm = get_llm()

        # Specific provider and model
        llm = get_llm(provider="claude", model="claude-sonnet-4-5-20250929")

        # Low temperature for factual tasks
        llm = get_llm(temperature=0.3)
    """
    # Defaults from settings
    provider_name = (provider or getattr(settings, 'LLM_PROVIDER', 'claude')).lower()

    # Default models per provider (2025/2026 models)
    default_models = {
        "openai": "gpt-4o-mini",
        "claude": "claude-sonnet-4-5-20250929",  # Claude 4.5 Sonnet
        "gemini": "gemini-2.5-flash"
    }

    model_name = model or getattr(settings, 'LLM_MODEL', None) or default_models.get(provider_name, "claude-sonnet-4-5-20250929")

    # API key resolution
    api_key_map = {
        "openai": ("OPENAI_API_KEY", "openai_api_key"),
        "claude": ("ANTHROPIC_API_KEY", "anthropic_api_key"),
        "gemini": ("GEMINI_API_KEY", "gemini_api_key")
    }

    env_key, settings_key = api_key_map.get(provider_name, ("OPENAI_API_KEY", "openai_api_key"))
    api_key = kwargs.get('api_key') or getattr(settings, settings_key, None) or os.getenv(env_key)

    # Create LangChain LLM
    if provider_name == "openai":
        return ChatOpenAI(
            model=model_name,
            temperature=temperature,
            api_key=api_key,
            max_retries=3
        )

    elif provider_name == "claude":
        return ChatAnthropic(
            model=model_name,
            temperature=temperature,
            api_key=api_key,
            max_retries=3
        )

    elif provider_name == "gemini":
        return ChatGoogleGenerativeAI(
            model=model_name,
            temperature=temperature,
            google_api_key=api_key
        )

    else:
        raise ValueError(f"Unsupported provider: {provider_name}. Supported: openai, claude, gemini")
