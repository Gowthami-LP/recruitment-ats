from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "Recruitment & Applicant Tracking System"
    VERSION: str = "1.0.0"

    DATABASE_URL: str = (
        "postgresql+psycopg://ats_user:ats_password@localhost:5432/recruitment_ats"
    )

    # No default on purpose: the app refuses to start without a real secret.
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_MB: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
