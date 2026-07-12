"""模型 provider 适配层, 统一封装真实聊天模型的差异."""

from collections.abc import Iterable
from typing import Protocol

from app.core.errors import InvalidProviderConfig
from app.schemas.config import ActiveProviderConfig


class ChatModelProtocol(Protocol):
    """聊天模型最小协议, 只暴露普通调用和流式调用."""

    def invoke(self, messages: list[dict[str, str]]) -> str: ...

    def stream(self, messages: list[dict[str, str]]) -> Iterable[str]: ...


class ProviderConfigProtocol(Protocol):
    """provider 工厂依赖的最小配置协议."""

    provider_type: str
    model: str
    base_url: str | None
    extra: dict
    api_key: str | None


class LangChainChatModelAdapter:
    """把 LangChain chat model 适配成项目内部统一协议."""

    def __init__(self, model) -> None:
        self.model = model

    def invoke(self, messages: list[dict[str, str]]) -> str:
        """把内部消息格式转换成 LangChain 可识别格式."""
        response = self.model.invoke([(message["role"], message["content"]) for message in messages])
        return getattr(response, "content", str(response))

    def stream(self, messages: list[dict[str, str]]) -> Iterable[str]:
        """只透传非空 chunk 内容, 让上层不用处理 provider 细节."""
        for chunk in self.model.stream([(message["role"], message["content"]) for message in messages]):
            content = getattr(chunk, "content", "")
            if content:
                yield content


class ProviderFactory:
    """根据配置创建具体聊天模型实例."""

    def create_chat_model(
        self,
        config: ActiveProviderConfig | ProviderConfigProtocol,
    ) -> ChatModelProtocol:
        if config.provider_type == "openai":
            return self._create_openai(config)
        if config.provider_type == "claude":
            return self._create_claude(config)
        if config.provider_type in {"ollama", "local"}:
            return self._create_ollama(config)
        raise InvalidProviderConfig(f"Provider type '{config.provider_type}' is configured but not implemented")

    def _create_openai(self, config: ProviderConfigProtocol) -> ChatModelProtocol:
        """创建 OpenAI 兼容接口的 LangChain 模型实例."""
        api_key = _require_api_key(config, "OpenAI")

        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(
            model=config.model,
            base_url=config.base_url,
            api_key=api_key,
            **config.extra,
        )
        return LangChainChatModelAdapter(model)

    def _create_claude(self, config: ProviderConfigProtocol) -> ChatModelProtocol:
        """创建 Claude/Anthropic 的 LangChain 模型实例."""
        api_key = _require_api_key(config, "Claude")

        from langchain_anthropic import ChatAnthropic

        model = ChatAnthropic(
            model_name=config.model,
            base_url=config.base_url,
            api_key=api_key,
            **config.extra,
        )
        return LangChainChatModelAdapter(model)

    def _create_ollama(self, config: ProviderConfigProtocol) -> ChatModelProtocol:
        """创建 Ollama 本地模型实例, 不需要 API key."""
        from langchain_ollama import ChatOllama

        model = ChatOllama(
            model=config.model,
            base_url=config.base_url,
            **config.extra,
        )
        return LangChainChatModelAdapter(model)


def _require_api_key(config: ProviderConfigProtocol, provider_name: str) -> str:
    """云端 provider 调用模型时必须有初始化阶段提交的 API key."""
    if config.api_key:
        return config.api_key
    raise InvalidProviderConfig(f"{provider_name} provider requires api_key")
