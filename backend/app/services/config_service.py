"""配置服务, 负责 provider 默认配置的默认值、校验和持久化."""

from app.core.errors import InvalidProviderConfig
from app.repositories.provider_config import ProviderConfigRepository
from app.schemas.config import ActiveProviderConfig, ProviderConfigRead, ProviderConfigUpdate


class ConfigService:
    """封装 provider 配置相关的业务规则."""

    allowed_provider_types = {"fake", "openai", "claude", "ollama", "local"}
    api_key_required_provider_types = {"openai", "claude"}

    def __init__(self, provider_configs: ProviderConfigRepository) -> None:
        self.provider_configs = provider_configs
        self._runtime_api_key: str | None = None

    def get_provider_config(self) -> ProviderConfigRead:
        """读取当前配置, 没有配置时回退到 fake provider."""
        active = self.provider_configs.get_active()
        if active is None:
            return ProviderConfigRead(provider_type="fake", model="fake-chat")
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
            return ActiveProviderConfig(provider_type="fake", model="fake-chat")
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

    def _validate(self, update: ProviderConfigUpdate) -> None:
        """执行最基础的 provider 配置合法性校验."""
        if update.provider_type not in self.allowed_provider_types:
            raise InvalidProviderConfig("Unsupported provider type")
        if not update.model.strip():
            raise InvalidProviderConfig("Provider model is required")
        if update.provider_type in self.api_key_required_provider_types and not update.api_key:
            raise InvalidProviderConfig("Provider api_key is required")
