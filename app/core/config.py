"""Typed settings loaded from environment variables and .env in this repo's root (see .env.example)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "postgresql://impactmesh:impactmesh@localhost:5432/impactmesh"
    # Schemas the MCP server is allowed to read. The client's data lives in "crm".
    mcp_allowed_schemas: str = "crm,staging"
    profile_schema: str = "crm"

    llm_provider: str = "ollama"  # "ollama" | "openai"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    llm_timeout_s: float = 60.0

    chroma_dir: str = str(BACKEND_DIR / ".chroma")
    embedding_backend: str = "sentence-transformers"  # or "onnx" (Chroma's bundled MiniLM, no torch)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    knowledge_dir: str = str(BACKEND_DIR / "knowledge")

    vendor_dir: str = str(BACKEND_DIR / "data" / "vendor")
    payments_api_url: str = "http://localhost:8101"
    customers_api_url: str = "http://localhost:8102"
    inventory_api_url: str = "http://localhost:8103"
    latency_slo_ms: int = 800

    cors_origins: str = "http://localhost:5173"

    # Sign-in: the first admin is created from these when there are no users yet.
    admin_username: str = "admin"
    admin_password: str = ""
    session_hours: int = 12

    @property
    def allowed_schemas(self) -> list[str]:
        return [s.strip() for s in self.mcp_allowed_schemas.split(",") if s.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
