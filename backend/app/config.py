from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"
DEFAULT_SQLITE_URL = f"sqlite:///{(PROJECT_ROOT / 'backend' / 'twiggy_genie.db').as_posix()}"


class Settings(BaseSettings):
    """Application settings loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "Twiggy Genie"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = False
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Database (PostgreSQL in Docker/production, SQLite supported for local dev/tests)
    database_url: str = DEFAULT_SQLITE_URL
    dataset_dir: str = str(DEFAULT_DATASET_DIR)

    # JWT Auth
    jwt_secret_key: str = "dev-insecure-change-me-in-production-twiggy-genie-secret-32b"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24 hours

    # Commerce / Order rules
    confirmation_ttl_seconds: int = 300  # 5 minutes
    high_value_order_threshold_inr: int = 2000  # Strictly > 2000 triggers extra confirmation
    delivery_fee_inr: int = 29
    tax_rate: float = 0.05  # 5% GST on subtotal
    avg_delivery_speed_kmph: float = 22.0
    delivery_traffic_buffer_minutes: int = 5
    lifecycle_step_seconds: int = 15  # Simulator step interval for auto-progression

    # MCP Server
    mcp_server_url: str = "http://127.0.0.1:8000/mcp"

    # Provider-independent LLM config
    llm_provider: Literal["auto", "gemini", "openai", "anthropic", "ollama", "mock"] = "auto"
    llm_model: str = ""
    llm_temperature: float = 0.0
    llm_max_tokens: int = 1024
    llm_request_timeout_seconds: float = 45.0
    llm_max_retries: int = 1
    llm_rate_limit_max_retries: int = 2
    llm_rate_limit_max_wait_seconds: float = 65.0
    agent_max_steps: int = 10
    agent_turn_timeout_seconds: float = 180.0

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-20241022"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def resolved_llm_provider(self) -> str:
        """Resolve which LLM provider to use based on explicit setting or configured keys."""
        if self.llm_provider != "auto":
            return self.llm_provider
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        if self.anthropic_api_key:
            return "anthropic"
        return "mock"

    def is_real_llm(self) -> bool:
        return self.resolved_llm_provider() in {"gemini", "openai", "anthropic", "ollama"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
