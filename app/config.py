from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    # App
    APP_NAME: str = "DocIntel"
    DEBUG: bool = False

    # Auth
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "secret"
    JWT_SECRET: str = "some-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 60

    # OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4"

    # Storage
    UPLOAD_DIR: Path = Path("uploads")
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: set = {"pdf", "txt"}

    # Database
    DATABASE_URL: str = "data/docintel.db"

    # Logging
    LOG_DIR: Path = Path("logs")
    LOG_LEVEL: str = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
