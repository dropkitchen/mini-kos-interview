"""Runtime configuration.

Values come from environment variables so the same code runs locally
(against moto), in CI, and in a real AWS account. Sensible local defaults
mean the project runs with zero setup.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KITCHENOS_", extra="ignore")

    # AWS / infra
    aws_region: str = "eu-west-1"
    event_bus_name: str = "kitchenos-bus"

    # DynamoDB table names (one table per aggregate to keep things obvious)
    devices_table: str = "kitchenos-devices"
    sessions_table: str = "kitchenos-sessions"
    recipes_table: str = "kitchenos-recipes"

    # Event transport: "eventbridge" (real AWS) or "memory" (local/tests)
    bus_transport: str = "eventbridge"


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return a cached Settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Clear the cache (used by tests that mutate the environment)."""
    global _settings
    _settings = None
