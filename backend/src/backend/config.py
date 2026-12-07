from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file = ".env")

    database_url: str
    admin_api_key: str
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Supabase Storage (cover images). Uploads return 503 until both are set in .env.
    supabase_url: str | None = None
    supabase_secret_key: str | None = None
    storage_bucket: str = "covers"
    max_cover_bytes: int = 5 * 1024 * 1024

    # Public address of the Next.js frontend, used to build each post's share_url.
    site_url: str = "http://localhost:3000"

settings = Settings()
