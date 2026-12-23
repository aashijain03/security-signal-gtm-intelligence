"""All configuration lives here and comes from environment variables / .env."""
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    database_url: str = f"sqlite:///{ROOT_DIR / 'security_signal.db'}"
    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_model: str = "claude-opus-5-6"
    anthropic_effort: str = "medium"
    anthropic_timeout_seconds: float = 120.0
    anthropic_max_retries: int = 3
    anthropic_output_attempts: int = 2
    research_mode: str = "auto"  # auto | live | demo
    webhook_secret: SecretStr = SecretStr("")
    max_csv_bytes: int = 5 * 1024 * 1024
    max_csv_rows: int = 2000
    stale_after_days: int = 180
    log_level: str = "INFO"

    @property
    def live_research_enabled(self) -> bool:
        mode = self.research_mode.lower()
        if mode == "demo":
            return False
        return mode == "live" or bool(self.anthropic_api_key.get_secret_value())


@lru_cache
def get_settings() -> Settings:
    return Settings()
