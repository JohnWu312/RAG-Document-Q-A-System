"""Pydantic schema 测试."""

import pytest

from app.schemas.chat import ChatRequest, Citation
from app.schemas.config import EmbeddingConfigRead, EmbeddingConfigUpdate, ProviderConfigUpdate


def test_chat_request_requires_question():
    """聊天请求至少要有问题文本."""
    request = ChatRequest(question="What is RAG?")
    assert request.question == "What is RAG?"
    assert request.session_id is None


def test_chat_request_ignores_runtime_provider_payload():
    """聊天请求不再接收 provider, 模型配置由初始化配置接口提供."""
    request = ChatRequest(
        question="What is RAG?",
        provider={
            "provider_type": "openai",
            "model": "gpt-4o-mini",
            "api_key": "sk-test",
        },
    )

    assert not hasattr(request, "provider")


def test_provider_config_accepts_api_key_without_ref():
    """初始化配置可以直接提交 API key."""
    config = ProviderConfigUpdate(
        provider_type="openai",
        model="gpt-compatible",
        base_url="https://example.test/v1",
        api_key="sk-test",
    )

    assert config.provider_type == "openai"
    assert config.api_key == "sk-test"


def test_embedding_config_requires_api_key_for_updates():
    """Embedding 配置更新必须提供仅用于进程内存的 API key."""
    config = EmbeddingConfigUpdate(
        model="embedding-3",
        base_url="https://open.bigmodel.cn/api/paas/v4/",
        api_key="sk-test",
    )

    assert config.api_key == "sk-test"


def test_embedding_config_update_rejects_missing_api_key():
    """Embedding 配置更新缺少 API key 时必须失败."""
    with pytest.raises(ValueError):
        EmbeddingConfigUpdate(
            model="embedding-3",
            base_url="https://open.bigmodel.cn/api/paas/v4/",
        )


def test_embedding_config_read_exposes_only_configuration_status():
    """Embedding 配置读取结果不包含 API key 明文."""
    config = EmbeddingConfigRead(
        model="embedding-3",
        base_url="https://open.bigmodel.cn/api/paas/v4/",
        api_key_configured=True,
        verified=False,
    )

    assert config.model == "embedding-3"
    assert not hasattr(config, "api_key")


def test_citation_shape_is_stable():
    """citation 结构应包含前端依赖的核心字段."""
    citation = Citation(
        document_id="doc-1",
        filename="guide.md",
        chunk_id="chunk-1",
        snippet="RAG uses retrieved context.",
        score=0.91,
    )
    assert citation.document_id == "doc-1"
    assert citation.score == 0.91
