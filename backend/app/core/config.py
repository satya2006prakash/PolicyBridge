"""
PolicyBridge AI — Application Configuration
Loads settings from environment variables / .env file.
"""
import os
from typing import Annotated, List
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from pydantic import field_validator, model_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "PolicyBridge AI"
    app_env: str = "development"
    debug: bool = False

    # Security
    secret_key: str = "CHANGE_THIS_IN_PRODUCTION"
    access_token_expire_minutes: int = 480  # 8 hours
    algorithm: str = "HS256"

    # Database
    database_url: str = "sqlite:///./policybridge.db"

    # File storage
    storage_path: str = "./storage/uploads"
    max_upload_size_mb: int = 50
    allowed_file_types: Annotated[List[str], NoDecode] = ["application/pdf"]

    # ChromaDB
    chroma_db_path: str = "./chroma_db"

    # LLM
    gemini_api_key: str = ""
    llm_model: str = "gemini-flash-lite-latest"
    embedding_model: str = "models/gemini-embedding-001"

    # CORS
    allowed_origins: Annotated[List[str], NoDecode] = ["http://localhost:5173", "http://localhost:3000"]

    @field_validator("allowed_origins", "allowed_file_types", mode="before")
    @classmethod
    def parse_csv_list(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # Rate limiting
    rate_limit_auth: str = "10/minute"
    rate_limit_analysis: str = "5/minute"

    # Seed admin
    seed_admin_email: str = "admin@policybridge.org"
    seed_admin_password: str = "ChangeMe123!"
    seed_admin_name: str = "System Administrator"

    @property
    def llm_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key != "YOUR_GEMINI_API_KEY_HERE")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @model_validator(mode="after")
    def apply_vercel_tmp_paths(self):
        """Vercel serverless filesystem is read-only outside /tmp."""
        if os.environ.get("VERCEL") == "1":
            if self.database_url == "sqlite:///./policybridge.db":
                self.database_url = "sqlite:////tmp/policybridge.db"
            if self.storage_path == "./storage/uploads":
                self.storage_path = "/tmp/storage/uploads"
            if self.chroma_db_path == "./chroma_db":
                self.chroma_db_path = "/tmp/chroma_db"
        return self


settings = Settings()
