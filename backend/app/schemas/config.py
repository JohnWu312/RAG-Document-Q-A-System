"""Provider 配置接口的读写模型."""

from pydantic import BaseModel, Field


class ProviderConfigBase(BaseModel):
    """provider 配置的公共字段."""

    provider_type: str
    model: str
    base_url: str | None = None
    extra: dict = Field(default_factory=dict)


class ProviderConfigRead(ProviderConfigBase):
    """对外返回的 provider 配置结构, 不包含 API key 明文."""

    api_key_configured: bool = False


class ProviderConfigUpdate(ProviderConfigBase):
    """客户端初始化或更新 provider 时提交的结构."""

    api_key: str | None = None


class ActiveProviderConfig(ProviderConfigBase):
    """服务内部调用模型时使用的 active provider 配置."""

    api_key: str | None = None


class EmbeddingConfigRead(BaseModel):
    """对外返回的 Embedding 配置, 不包含 API key 明文."""

    model: str
    base_url: str
    api_key_configured: bool = False
    verified: bool = False


class EmbeddingConfigUpdate(BaseModel):
    """更新 Embedding 配置时提交的字段."""

    model: str
    base_url: str
    api_key: str
