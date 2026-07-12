"""聊天服务层测试."""

import json
from pathlib import Path

import pytest
from conftest import FakeEmbeddingGate, FakeProviderFactory, FakeVectorStore

from app.core.errors import ProviderInvocationError
from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.repositories.provider_config import ProviderConfigRepository
from app.repositories.qa_logs import QALogRepository
from app.schemas.chat import ChatRequest
from app.schemas.config import ProviderConfigUpdate
from app.services.chat_service import ChatService
from app.services.config_service import ConfigService
from app.services.document_service import DocumentService


@pytest.fixture
def services(tmp_path: Path):
    """构造文档服务和聊天服务, 复用同一套临时数据库."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    vector_store = FakeVectorStore()
    documents = DocumentRepository(database)
    document_service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    config_service = ConfigService(ProviderConfigRepository(database))
    config_service.provider_configs.save_active("local", "test-chat", None, {})
    chat_service = ChatService(
        vector_store=vector_store,
        sessions=ChatSessionRepository(database),
        logs=QALogRepository(database),
        config_service=config_service,
        provider_factory=FakeProviderFactory(),
    )
    return document_service, chat_service


def test_ask_returns_answer_with_citations(services):
    """普通问答应返回答案, 并标记出引用来自哪个文档."""
    document_service, chat_service = services
    doc = document_service.upload("guide.md", b"RAG means retrieval augmented generation.")

    response = chat_service.ask(ChatRequest(question="RAG means what?"))

    assert "RAG" in response.answer
    assert response.session_id
    assert response.citations[0].document_id == doc.id


def test_follow_up_reuses_session_history(services):
    """同一 session 的追问应复用历史上下文."""
    _document_service, chat_service = services
    first = chat_service.ask(ChatRequest(question="Remember the topic is RAG"))
    second = chat_service.ask(
        ChatRequest(question="What was the previous topic?", session_id=first.session_id)
    )

    assert second.session_id == first.session_id
    assert "RAG" in second.answer


def test_chat_uses_initialized_provider_without_request_provider(services):
    """聊天请求只传问题时, 应使用初始化阶段保存的 provider 配置."""
    document_service, chat_service = services
    document_service.upload("guide.md", b"RAG means retrieval augmented generation.")
    chat_service.config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="local",
            model="test-chat",
            base_url="http://127.0.0.1:11434",
        )
    )

    response = chat_service.ask(ChatRequest(question="RAG means what?"))

    assert "RAG" in response.answer


def test_ask_normalizes_ascii_provider_errors(services):
    """provider 返回编码异常时, 对外应转换成稳定可读的错误."""
    _document_service, chat_service = services

    class BrokenModel:
        def invoke(self, _messages):
            raise UnicodeEncodeError("ascii", "中文问题", 0, 2, "ordinal not in range(128)")

        def stream(self, _messages):
            return iter(())

    chat_service.provider_factory = _ProviderFactoryStub(BrokenModel())

    with pytest.raises(ProviderInvocationError) as exc_info:
        chat_service.ask(ChatRequest(question="你好, 帮我总结一下"))

    assert "不支持中文" in str(exc_info.value)


def test_ask_persists_full_trace_with_exact_model_messages(services):
    """普通问答成功时应持久化完整检索内容和模型实际输入输出."""
    document_service, chat_service = services
    content = "RAG trace content " + ("x" * 240) + " full-body-tail"
    document_service.upload("trace.md", content.encode())

    class RecordingModel:
        messages = None

        def invoke(self, messages):
            self.messages = messages
            return "trace answer"

        def stream(self, _messages):
            return iter(())

    model = RecordingModel()
    chat_service.provider_factory = _ProviderFactoryStub(model)

    response = chat_service.ask(ChatRequest(question="trace question"))
    log = chat_service.logs.get_log(response.log_id)

    assert log.trace["retrieval_query"] == "trace question"
    assert log.trace["retrieved_chunks"][0]["content"] == content
    assert set(log.trace["retrieved_chunks"][0]) == {
        "chunk_id",
        "document_id",
        "filename",
        "content",
        "score",
    }
    assert log.trace["messages"] == model.messages
    assert log.trace["model_output"] == "trace answer"
    assert log.trace["provider"] == {"type": "local", "model": "test-chat"}
    assert log.trace["latency_ms"] >= 0
    assert log.trace["error"] is None


def test_ask_persists_provider_failure_without_api_key(services):
    """普通问答失败时应保存可审计 trace, 且日志和异常都不得泄露 API Key."""
    _document_service, chat_service = services
    secret = "sk-active-secret"
    chat_service.config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="openai",
            model="secret-model",
            api_key=secret,
        )
    )

    class BrokenModel:
        messages = None

        def invoke(self, messages):
            self.messages = messages
            raise RuntimeError(f"provider rejected API key {secret}")

        def stream(self, _messages):
            return iter(())

    model = BrokenModel()
    chat_service.provider_factory = _ProviderFactoryStub(model)

    with pytest.raises(ProviderInvocationError) as exc_info:
        chat_service.ask(ChatRequest(question="secret failure"))

    summary = chat_service.logs.list_logs()[0]
    log = chat_service.logs.get_log(summary.id)
    serialized_trace = json.dumps(log.trace)
    assert secret not in str(exc_info.value)
    assert secret not in summary.error
    assert secret not in serialized_trace
    assert log.trace["error"] == "模型调用失败"
    assert "provider rejected" not in log.trace["error"]
    assert log.trace["messages"] == model.messages
    assert log.trace["model_output"] is None
    assert log.trace["provider"] == {"type": "openai", "model": "secret-model"}


class _ProviderFactoryStub:
    def __init__(self, model) -> None:
        self.model = model

    def create_chat_model(self, _config):
        return self.model
