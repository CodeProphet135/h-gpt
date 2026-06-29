"""Typed settings loaded from the environment / .env file via pydantic-settings."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # `env_file=".env"` means these are read from .env automatically.
    # Field names map to UPPER_SNAKE env vars (case-insensitive).
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str
    agent_model: str = "gpt-4o-mini"
    agent_max_tool_iterations: int = 5


# A single shared instance. Importing this will raise if OPENAI_API_KEY is missing,
# which is exactly the early, loud failure we want.
settings = Settings()
