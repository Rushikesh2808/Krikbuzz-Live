from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    ai_timeout_seconds: float = 8
    ai_cooldown_seconds: int = 30

    openrouter_api_key: str = ""
    openrouter_model: str = "openrouter/free"
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_model: str = "@cf/meta/llama-3.1-8b-instruct"

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ]
    ball_retention_limit: int = 86400
    retention_interval_seconds: int = 300
    retention_batch_size: int = 500

    push_enabled: bool = False
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = ""

    ai_commentary_interval_seconds: int = 60
    ai_summary_interval_seconds: int = 120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()