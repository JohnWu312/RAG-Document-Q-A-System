"""配置服务层测试."""

from pathlib import Path

import pytest

from app.core.errors import InvalidProviderConfig
from app.repositories.database import Database
from app.repositories.provider_config import ProviderConfigRepository
from app.schemas.config import ProviderConfigUpdate
from app.services.config_service import ConfigService


@pytest.fixture
def config_service(tmp_path: Path):
    """构造带临时数据库的配置服务."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    return ConfigService(ProviderConfigRepository(database))


def test_update_provider_config_keeps_api_key_in_memory(config_service):
    """初始化配置里的 API key 只进入内存态 active provider, 不进入回显结构."""
    saved = config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="openai",
            model="gpt-compatible",
            base_url="https://api.example.test/v1",
            api_key="sk-test",
        )
    )

    active = config_service.get_active_provider_config()

    assert saved.provider_type == "openai"
    assert saved.api_key_configured is True
    assert not hasattr(saved, "api_key")
    assert active.api_key == "sk-test"


def test_update_provider_config_rejects_missing_model(config_service):
    """缺失模型名时应抛出业务异常."""
    with pytest.raises(InvalidProviderConfig):
        config_service.update_provider_config(
            ProviderConfigUpdate(provider_type="openai", model="", api_key="sk-test")
        )


def test_update_provider_config_requires_api_key_for_cloud_provider(config_service):
    """云端 provider 初始化时必须提交 API key."""
    with pytest.raises(InvalidProviderConfig):
        config_service.update_provider_config(
            ProviderConfigUpdate(provider_type="claude", model="claude-sonnet-4-5")
        )


def test_update_provider_config_accepts_ollama_without_api_key(config_service):
    """Ollama 是本地模型服务, 不需要 API key."""
    saved = config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="ollama",
            model="llama3.1",
            base_url="http://127.0.0.1:11434",
        )
    )

    assert saved.provider_type == "ollama"
    assert saved.api_key_configured is False
