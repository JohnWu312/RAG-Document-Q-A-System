"""应用基础配置, 支持通过环境变量覆盖默认值."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """集中定义后端运行期配置."""
    app_name: str = "Document Q&A Backend"
    data_dir: Path = Path(".data")
    database_path: Path = Path(".data/app.db")
    vector_store_dir: Path = Path(".data/vector_store")
    max_history_messages: int = 8
    default_provider_type: str = "fake"
    default_model: str = "fake-chat"

    model_config = SettingsConfigDict(env_prefix="RAG_", env_file=".env")


@lru_cache
def get_settings() -> Settings:
    """缓存配置对象, 避免在一次进程生命周期内重复解析环境变量."""
    return Settings()
