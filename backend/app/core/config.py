from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite+pysqlite:///./codelith.db"
    model_provider: str = "google"
    gemma_model_id: str = "gemma-3-27b-it"
    google_api_key: str = ""
    frontend_url: str = "http://localhost:4173"
    frontend_urls: str = ""
    workspace_root: str = "../workspace"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    sandbox_mode: str = "disabled"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

