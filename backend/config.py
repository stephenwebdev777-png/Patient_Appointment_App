from functools import lru_cache
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Psychotherapy Clinic Management API"
    environment: str = "development"

    # Security
    secret_key: str = "CHANGE_ME_SECRET_KEY"
    access_token_expire_minutes: int = 60 * 8  # 8 hours
    session_cookie_name: str = "clinic_session"

    # Database
    database_url: str = "postgresql+psycopg2://clinic_user:clinic_password@db:5432/clinic_db"

    # Business rules
    daily_appointment_limit_per_doctor: int = 30
    appointment_buffer_minutes: int = 0

    # CORS / frontend
    backend_cors_origins: list[str] = ["http://localhost:3000"]

    # Timezone
    timezone: str = "UTC"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    if settings.environment.lower() == "development":
        if not os.getenv("DATABASE_URL"):
            settings.database_url = "sqlite:///./clinic_dev.db"
    return settings

