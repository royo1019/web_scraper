from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, resolved relative to this file so it works from any directory.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    # Read from backend/.env locally and from Vercel env vars in production.
    # When unset, the SDK falls back to its own credential lookup.
    anthropic_api_key: SecretStr | None = None
    claude_model: str = "claude-haiku-5-5"
    claude_timeout_seconds: float = 40.0
    claude_max_tokens: int = 8000

    fetch_timeout_seconds: float = 10.0
    max_redirects: int = 5
    max_page_bytes: int = 5 * 1024 * 1024
    max_content_chars: int = 60_000
    # Pages with any readable text are summarized, however short.
    # NO_CONTENT is returned only below this (i.e. no text at all).
    min_words: int = 1
    # If trafilatura finds fewer words than this, also try the
    # BeautifulSoup fallback and keep whichever found more text.
    fallback_threshold_words: int = 50
    max_url_length: int = 2048

    rate_limit_per_minute: int = 5
    rate_limit_per_day: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
