from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    APP_NAME: str = "Purplle Store Intelligence System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "postgresql://purplle:purplle123@db:5432/purplle_store"

    # CORS
    FRONTEND_URL: str = "http://localhost:5173"

    # AI Pipeline
    USE_MOCK_DATA: bool = True
    YOLO_MODEL_PATH: str = "models/yolov11n.pt"
    YOLO_CONFIDENCE_THRESHOLD: float = 0.5
    TRACKING_MAX_AGE: int = 30
    TRACKING_MIN_HITS: int = 3

    # Store Config
    STORE_NAME: str = "Purplle Beauty Store - MG Road"
    STORE_ZONES: list = [
        "Skincare", "Makeup", "Haircare",
        "Fragrance", "Personal Care", "Billing"
    ]

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
