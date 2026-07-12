"""配置服务层测试."""

from pathlib import Path

import pytest

from app.core.errors import InvalidEmbeddingConfig, InvalidProviderConfig
from app.repositories.database import Database
from app.repositories.embedding_config import EmbeddingConfigRepository
from app.repositories.provider_config import ProviderConfigRepository
from app.schemas.config import EmbeddingConfigUpdate, ProviderConfigUpdate
from app.services.config_service import ConfigService


@pytest.fixture
def config_service(tmp_path: Path):
    """构造带临时数据库的配置服务."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    return ConfigService(
        ProviderConfigRepository(database),
        EmbeddingConfigRepository(database),
    )


def test_embedding_config_update_marks_current_runtime_config_verified(config_service):
    saved = config_service.update_embedding_config(
        EmbeddingConfigUpdate(
            model="embedding-3",
            base_url="https://example.test/v1",
            api_key="secret",
        )
    )

    assert saved.verified is True
    assert saved.api_key_configured is True
    assert not hasattr(saved, "api_key")


def test_embedding_config_update_replaces_the_current_config(config_service):
    config_service.update_embedding_config(
        EmbeddingConfigUpdate(
            model="embedding-3",
            base_url="https://verified.example.test/v1",
            api_key="verified-secret",
        )
    )
    config_service.update_embedding_config(
        EmbeddingConfigUpdate(
            model="embedding-4",
            base_url="https://replacement.example.test/v1",
            api_key="replacement-secret",
        )
    )

    current = config_service.get_embedding_config()
    assert current.model == "embedding-4"
    assert current.base_url == "https://replacement.example.test/v1"
    assert current.api_key_configured is True
    assert current.verified is True


def test_require_verified_embedding_rejects_missing_runtime_configuration(config_service):
    with pytest.raises(InvalidEmbeddingConfig):
        config_service.require_verified_embedding()


def test_create_verified_embeddings_uses_the_runtime_only_api_key(config_service, monkeypatch):
    """向量库工厂每次都使用已验证的当前配置创建 Embedding 客户端."""
    created = {}

    class FakeEmbeddings:
        def __init__(self, **kwargs):
            created.update(kwargs)

        def embed_query(self, _text):
            return [1.0]

    monkeypatch.setattr("app.services.config_service.OpenAIEmbeddings", FakeEmbeddings)
    config_service.update_embedding_config(
        EmbeddingConfigUpdate(
            model="embedding-3",
            base_url="https://example.test/v1",
            api_key="embedding-secret",
        )
    )

    config_service.create_verified_embeddings()

    assert created == {
        "model": "embedding-3",
        "base_url": "https://example.test/v1",
        "api_key": "embedding-secret",
    }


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


def test_openai_provider_requires_key_but_ollama_does_not(config_service):
    with pytest.raises(InvalidProviderConfig):
        config_service.update_provider_config(
            ProviderConfigUpdate(provider_type="openai", model="gpt", api_key=None)
        )

    saved = config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="ollama",
            model="llama3.1",
            base_url="http://127.0.0.1:11434",
        )
    )

    assert saved.provider_type == "ollama"


@pytest.mark.parametrize("provider_type", ["ollama", "local"])
def test_local_provider_requires_base_url(config_service, provider_type):
    """Ollama/local 无需 API key, 但必须有可用连接地址."""
    with pytest.raises(InvalidProviderConfig) as exc_info:
        config_service.update_provider_config(
            ProviderConfigUpdate(
                provider_type=provider_type,
                model="qwen-local",
                base_url="   ",
            )
        )

    assert str(exc_info.value) == "Provider base_url is required"


def test_update_provider_config_rejects_fake_provider(config_service):
    with pytest.raises(InvalidProviderConfig):
        config_service.update_provider_config(
            ProviderConfigUpdate(provider_type="fake", model="fake-chat")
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
