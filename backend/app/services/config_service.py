"""配置服务, 负责聊天和 Embedding 配置的校验与持久化."""

from typing import ClassVar

from langchain_openai import OpenAIEmbeddings

from app.core.errors import InvalidEmbeddingConfig, InvalidProviderConfig
from app.repositories.embedding_config import EmbeddingConfigRepository
from app.repositories.provider_config import ProviderConfigRepository
from app.schemas.config import (
    ActiveProviderConfig,
    EmbeddingConfigRead,
    EmbeddingConfigUpdate,
    ProviderConfigRead,
    ProviderConfigUpdate,
)


class ConfigService:
    """封装 provider 配置相关的业务规则."""

    allowed_provider_types: ClassVar[set[str]] = {"openai", "claude", "ollama", "local"}
    api_key_required_provider_types: ClassVar[set[str]] = {"openai", "claude"}

    def __init__(
        self,
        provider_configs: ProviderConfigRepository,
        embedding_configs: EmbeddingConfigRepository | None = None,
    ) -> None:
        self.provider_configs = provider_configs
        self.embedding_configs = embedding_configs
        self._runtime_api_key: str | None = None
        self._runtime_embedding_api_key: str | None = None
        self._embedding_verified = False

    def get_provider_config(self) -> ProviderConfigRead:
        """读取当前聊天 provider 配置."""
        active = self.provider_configs.get_active()
        if active is None:
            raise InvalidProviderConfig("Chat provider configuration is required")
        return ProviderConfigRead(
            provider_type=active.provider_type,
            model=active.model,
            base_url=active.base_url,
            extra=active.extra,
            api_key_configured=bool(self._runtime_api_key),
        )

    def get_active_provider_config(self) -> ActiveProviderConfig:
        """读取服务内部调用模型时使用的 active provider 配置."""
        active = self.provider_configs.get_active()
        if active is None:
            raise InvalidProviderConfig("Chat provider configuration is required")
        return ActiveProviderConfig(
            provider_type=active.provider_type,
            model=active.model,
            base_url=active.base_url,
            extra=active.extra,
            api_key=self._runtime_api_key,
        )

    def update_provider_config(self, update: ProviderConfigUpdate) -> ProviderConfigRead:
        """更新当前激活的 provider 配置, API key 只保存在内存中."""
        self._validate(update)
        saved = self.provider_configs.save_active(
            update.provider_type,
            update.model.strip(),
            update.base_url,
            update.extra,
        )
        self._runtime_api_key = update.api_key
        return ProviderConfigRead(
            provider_type=saved.provider_type,
            model=saved.model,
            base_url=saved.base_url,
            extra=saved.extra,
            api_key_configured=bool(self._runtime_api_key),
        )

    def get_embedding_config(self) -> EmbeddingConfigRead:
        """读取 Embedding 配置, 只暴露运行时密钥和验证状态."""

        embedding_configs = self._require_embedding_repository()
        active = embedding_configs.get_active()
        if active is None:
            return EmbeddingConfigRead(model="", base_url="")
        return EmbeddingConfigRead(
            model=active.model,
            base_url=active.base_url,
            api_key_configured=bool(self._runtime_embedding_api_key),
            verified=self._embedding_verified,
        )

    def update_embedding_config(self, update: EmbeddingConfigUpdate) -> EmbeddingConfigRead:
        """保存 Embedding 配置和仅存在于当前进程的 API Key."""

        self._validate_embedding(update)
        saved = self._require_embedding_repository().save_active(
            update.model.strip(),
            update.base_url.strip(),
        )
        self._runtime_embedding_api_key = update.api_key
        self._embedding_verified = True
        return EmbeddingConfigRead(
            model=saved.model,
            base_url=saved.base_url,
            api_key_configured=True,
            verified=True,
        )

    def invalidate_embedding_verification(self) -> None:
        """索引失败后撤销当前配置的可用状态, 直到用户再次保存并初始化成功."""
        self._embedding_verified = False

    def require_verified_embedding(self) -> EmbeddingConfigRead:
        """确保当前进程持有可用于建立索引的 Embedding 配置."""
        config = self.get_embedding_config()
        if not config.verified:
            raise InvalidEmbeddingConfig("未配置向量模型")
        return config

    def create_verified_embeddings(self) -> OpenAIEmbeddings:
        """按当前已验证的运行时配置创建新的 Embedding 客户端."""
        config = self.require_verified_embedding()
        return OpenAIEmbeddings(
            model=config.model,
            base_url=config.base_url,
            api_key=self._runtime_embedding_api_key,
        )

    def _validate(self, update: ProviderConfigUpdate) -> None:
        """执行最基础的 provider 配置合法性校验."""
        if update.provider_type not in self.allowed_provider_types:
            raise InvalidProviderConfig("不支持的 provider type")
        if not update.model.strip():
            raise InvalidProviderConfig("Provider model is required")
        if update.provider_type in {"ollama", "local"} and not (update.base_url and update.base_url.strip()):
            raise InvalidProviderConfig("Provider base_url is required")
        if update.provider_type in self.api_key_required_provider_types and not update.api_key:
            raise InvalidProviderConfig("Provider api_key is required")

    def _validate_embedding(self, update: EmbeddingConfigUpdate) -> None:
        """校验 Embedding 索引前必须具备的连接参数."""

        if not update.model.strip():
            raise InvalidEmbeddingConfig("Embedding model is required")
        if not update.base_url.strip():
            raise InvalidEmbeddingConfig("Embedding base_url is required")
        if not update.api_key.strip():
            raise InvalidEmbeddingConfig("Embedding api_key is required")

    def _require_embedding_repository(self) -> EmbeddingConfigRepository:
        """取得已注入的 Embedding 配置仓储."""
        if self.embedding_configs is None:
            raise InvalidEmbeddingConfig("Embedding configuration storage is unavailable")
        return self.embedding_configs
