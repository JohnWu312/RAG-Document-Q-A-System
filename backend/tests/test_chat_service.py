"""聊天服务层测试."""

from pathlib import Path

import pytest

from app.core.errors import ProviderInvocationError
from app.rag.providers import ProviderFactory
from app.rag.vector_store import InMemoryVectorStore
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
    vector_store = InMemoryVectorStore()
    documents = DocumentRepository(database)
    document_service = DocumentService(documents, vector_store)
    config_service = ConfigService(ProviderConfigRepository(database))
    chat_service = ChatService(
        vector_store=vector_store,
        sessions=ChatSessionRepository(database),
        logs=QALogRepository(database),
        config_service=config_service,
        provider_factory=ProviderFactory(),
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
        ProviderConfigUpdate(provider_type="fake", model="fake-chat")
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
        chat_service.ask(ChatRequest(question="你好，帮我总结一下"))

    assert "不支持中文" in str(exc_info.value)


class _ProviderFactoryStub:
    def __init__(self, model) -> None:
        self.model = model

    def create_chat_model(self, _config):
        return self.model
