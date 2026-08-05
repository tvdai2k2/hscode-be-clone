"""
app/config.py
Environment & configuration settings.
Đọc cấu hình từ biến môi trường (.env) bằng pydantic-settings.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ---- App ----
    APP_NAME: str = "HS Code Suggestion API"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = True

    # ---- Database ----
    POSTGRES_DSN: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/hscode"
    POSTGRES_ASYNC_DSN: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/hscode"

    # ---- Celery / Redis ----
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    # Giới hạn thời gian mỗi task để một job treo không giữ worker slot vô hạn.
    CELERY_TASK_SOFT_TIME_LIMIT: int = 900
    CELERY_TASK_TIME_LIMIT: int = 1020

    # ---- Vector DB (Qdrant) ----
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "hs_code_profiles"
    QDRANT_TIMEOUT: float = 15.0

    # ---- Keyword search (OpenSearch) ----
    OPENSEARCH_HOST: str = "localhost"
    OPENSEARCH_PORT: int = 9200
    OPENSEARCH_INDEX: str = "hs_code_bm25"
    OPENSEARCH_TIMEOUT: float = 15.0

    # ---- Embedding (BGE-M3, self-host) ----
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"
    EMBEDDING_ENDPOINT: str | None = None  # None => load local model in-process

    # ---- Reranker (BGE-reranker-v2-m3, self-host) ----
    RERANKER_MODEL_NAME: str = "BAAI/bge-reranker-v2-m3"
    RERANKER_ENDPOINT: str | None = None

    # ---- LLM (Gemma, self-host via vLLM / Ollama / TGI) ----
    LLM_BASE_URL: str = "http://localhost:8000/v1"
    LLM_MODEL_NAME: str = "gemma-2-9b-it"
    LLM_API_KEY: str = "not-needed"
    LLM_TIMEOUT: float = 120.0

    # ---- OCR (DMS OCR) ----
    DMS_OCR_ENDPOINT: str = "http://localhost:9001/ocr"
    DMS_OCR_API_KEY: str = ""

    # ---- Vision (Gemma multimodal, self-host) ----
    VISION_ENDPOINT: str = "http://localhost:8001/v1"

    # ---- Retrieval / ranking tunables ----
    CANDIDATE_TOP_K: int = 15
    FINAL_TOP_K: int = 5
    HYBRID_SEMANTIC_WEIGHT: float = 0.6
    HYBRID_KEYWORD_WEIGHT: float = 0.4


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
