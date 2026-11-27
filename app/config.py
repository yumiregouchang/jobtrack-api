from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Values come from environment variables first, then the .env file, then these defaults."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://jobtrack:jobtrack@localhost:5432/jobtrack"
    max_upload_bytes: int = 1_000_000


settings = Settings()
