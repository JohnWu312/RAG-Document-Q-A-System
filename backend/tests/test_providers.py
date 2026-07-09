"""Provider 适配层测试."""

import sys
from types import SimpleNamespace

import pytest

from app.core.errors import InvalidProviderConfig
from app.rag.providers import FakeChatModel, ProviderFactory


def test_fake_chat_model_returns_deterministic_answer():
    """fake 模型应返回可预测的确定性答案."""
    model = FakeChatModel()

    answer = model.invoke([{"role": "user", "content": "What is RAG?"}])

    assert "What is RAG?" in answer


def test_fake_chat_model_streams_answer_chunks():
    """fake 模型的流式接口应能产出分块内容."""
    model = FakeChatModel()

    chunks = list(model.stream([{"role": "user", "content": "stream?"}]))

    assert chunks
    assert "".join(chunks)


def test_provider_factory_requires_claude_api_key():
    """Claude provider 缺少 API key 时应被拒绝."""
    config = SimpleNamespace(
        provider_type="claude",
        model="claude-sonnet-4-5",
        base_url=None,
        extra={},
        api_key=None,
    )

    with pytest.raises(InvalidProviderConfig):
        ProviderFactory().create_chat_model(config)


def test_provider_factory_accepts_openai_api_key(monkeypatch):
    """OpenAI provider 应使用初始化配置里的 API key."""
    captured: dict[str, str | None] = {}

    class DummyChatOpenAI:
        def __init__(self, model, base_url=None, api_key=None, **kwargs):
            captured["model"] = model
            captured["base_url"] = base_url
            captured["api_key"] = api_key

        def invoke(self, _messages):
            return SimpleNamespace(content="ok")

        def stream(self, _messages):
            yield SimpleNamespace(content="ok")

    monkeypatch.setitem(sys.modules, "langchain_openai", SimpleNamespace(ChatOpenAI=DummyChatOpenAI))
    config = SimpleNamespace(
        provider_type="openai",
        model="gpt-4o-mini",
        base_url="https://api.example.test/v1",
        extra={},
        api_key="sk-runtime",
    )

    model = ProviderFactory().create_chat_model(config)

    assert model is not None
    assert captured["api_key"] == "sk-runtime"


def test_provider_factory_creates_ollama_provider_without_api_key():
    """Ollama provider 可以不依赖 API key 创建模型实例."""
    config = SimpleNamespace(
        provider_type="ollama",
        model="llama3.1",
        base_url="http://127.0.0.1:11434",
        extra={},
        api_key=None,
    )

    model = ProviderFactory().create_chat_model(config)

    assert model is not None


def test_provider_factory_rejects_unknown_provider():
    """未知 provider 类型应被明确拒绝."""
    config = SimpleNamespace(
        provider_type="unknown",
        model="test",
        base_url=None,
        extra={},
        api_key=None,
    )

    with pytest.raises(InvalidProviderConfig):
        ProviderFactory().create_chat_model(config)
