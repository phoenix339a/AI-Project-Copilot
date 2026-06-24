"""应用配置。

配置统一来自 `.env`。PostgreSQL 用于会话、运行结果和审计日志持久化；
不可用时项目会自动降级为内存模式，方便本地演示。
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI 项目协作助手"
    app_env: str = "development"
    backend_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    use_mock_llm: bool = True
    openai_api_key: str | None = None
    openai_base_url: str | None = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-v4-pro"

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/ai_project_copilot"
    )
    audit_table: str = "agent_audit_logs"
    max_review_rounds: int = 3

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.backend_cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
