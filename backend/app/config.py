"""Settings come from backend/.env (see .env.example). Everything has a local default."""
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # SQLite out of the box. For PostgreSQL:
    # postgresql+psycopg://reviewintel:reviewintel@localhost:5432/reviewintel
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'reviewintel.db').as_posix()}"
    jwt_secret: str = ""
    token_hours: int = 12
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    demo_admin_email: str = "admin@reviewintel.example"
    demo_admin_password: str = "change-me-admin-123"
    demo_customer_email: str = "customer@reviewintel.example"
    demo_customer_password: str = "change-me-user-123"

    # "lexicon" (VADER + product word list) or "transformer" (needs requirements-ml.txt)
    sentiment_backend: str = "lexicon"
    transformer_model: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"

    # Any OpenAI-compatible chat endpoint. Left empty, summaries are built from the numbers.
    # The key is read here, on the server, and is never sent to the browser.
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = ""
    llm_timeout_seconds: float = 20.0
    llm_temperature: float = 0.2  # a negative value leaves it out, for models that reject the setting

    # Domains whose published review markup you have permission to collect.
    review_source_domains: str = ""

    upload_dir: Path = BACKEND_DIR / "uploads"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if not settings.jwt_secret:
        key_file = BACKEND_DIR / ".secret_key"
        if not key_file.exists():
            key_file.write_text(secrets.token_hex(32))
        settings.jwt_secret = key_file.read_text().strip()
    return settings
