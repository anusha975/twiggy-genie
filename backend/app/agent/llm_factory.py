from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.config import get_settings

# Estimated USD per 1M tokens (input, output) for cost tracking in evals/UI
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "claude-3-5-sonnet-20241022": (3.00, 15.00),
    "claude-3-5-haiku-20241022": (0.80, 4.00),
}


@dataclass
class LLMDescriptor:
    provider: str
    model: str
    is_real_llm: bool
    llm: Any | None


def estimate_llm_cost_usd(model: str, input_tokens: int, output_tokens: int, is_real_llm: bool) -> float:
    if not is_real_llm:
        return 0.0
    in_price, out_price = MODEL_PRICING_PER_1M.get(model, (0.20, 0.80))
    return round((input_tokens / 1_000_000) * in_price + (output_tokens / 1_000_000) * out_price, 6)


def build_llm() -> LLMDescriptor:
    """Create a provider-independent LangChain chat model from .env settings."""
    settings = get_settings()
    provider = settings.resolved_llm_provider()

    if provider == "gemini":
        if not settings.gemini_api_key:
            return LLMDescriptor(provider="mock", model="deterministic-mock", is_real_llm=False, llm=None)
        from langchain_google_genai import ChatGoogleGenerativeAI

        model = settings.llm_model or settings.gemini_model
        kwargs: dict[str, Any] = {
            "model": model,
            "google_api_key": settings.gemini_api_key,
            "max_output_tokens": settings.llm_max_tokens,
            "timeout": settings.llm_request_timeout_seconds,
            # Disable rapid SDK retries so graph.py honors Gemini's retryDelay cleanly
            "max_retries": 0,
        }
        # Gemini 3.x models use fixed sampling defaults and warn if temperature is passed
        if not model.startswith("gemini-3"):
            kwargs["temperature"] = settings.llm_temperature
        llm = ChatGoogleGenerativeAI(**kwargs)
        return LLMDescriptor(provider="gemini", model=model, is_real_llm=True, llm=llm)

    if provider == "openai":
        if not settings.openai_api_key:
            return LLMDescriptor(provider="mock", model="deterministic-mock", is_real_llm=False, llm=None)
        from langchain_openai import ChatOpenAI

        model = settings.llm_model or settings.openai_model
        llm = ChatOpenAI(
            model=model,
            api_key=settings.openai_api_key,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            timeout=settings.llm_request_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
        return LLMDescriptor(provider="openai", model=model, is_real_llm=True, llm=llm)

    if provider == "anthropic":
        if not settings.anthropic_api_key:
            return LLMDescriptor(provider="mock", model="deterministic-mock", is_real_llm=False, llm=None)
        from langchain_anthropic import ChatAnthropic

        model = settings.llm_model or settings.anthropic_model
        llm = ChatAnthropic(
            model=model,
            api_key=settings.anthropic_api_key,
            temperature=settings.llm_temperature,
            max_tokens=settings.llm_max_tokens,
            timeout=settings.llm_request_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
        return LLMDescriptor(provider="anthropic", model=model, is_real_llm=True, llm=llm)

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        model = settings.llm_model or settings.ollama_model
        llm = ChatOllama(
            model=model,
            base_url=settings.ollama_base_url,
            temperature=settings.llm_temperature,
        )
        return LLMDescriptor(provider="ollama", model=model, is_real_llm=True, llm=llm)

    return LLMDescriptor(provider="mock", model="deterministic-mock", is_real_llm=False, llm=None)
