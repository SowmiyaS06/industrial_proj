from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    app_name: str = "AI PDF Summarizer"
    mongo_uri: str
    mongo_db_name: str = "pdf_summarizer"
    mongo_connect_timeout_ms: int = 10000
    api_key: str = ""

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = ""
    openai_site_url: str = ""
    openai_app_title: str = "AI PDF Summarizer"
    preload_embedding_model: bool = False

    upload_dir: str = str((BASE_DIR / "uploads").resolve())
    faiss_dir: str = str((BASE_DIR / "uploads" / "indexes").resolve())
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174"
    )

    max_file_size_mb: int = 25
    store_extracted_text: bool = False

    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def base_dir_path(self) -> Path:
        return BASE_DIR

    def resolve_data_path(self, value: str) -> Path:
        candidate = Path(value)
        if candidate.is_absolute():
            return candidate
        return (self.base_dir_path / candidate).resolve()

    @property
    def upload_dir_path(self) -> Path:
        return self.resolve_data_path(self.upload_dir)

    @property
    def faiss_dir_path(self) -> Path:
        return self.resolve_data_path(self.faiss_dir)


@lru_cache
def get_settings() -> Settings:
    return Settings()
