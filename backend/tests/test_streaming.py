"""聊天流式输出测试."""

from pathlib import Path

import pytest

from app.rag.providers import ProviderFactory
from app.rag.vector_store import InMemoryVectorStore
from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.repositories.provider_config import ProviderConfigRepository
from app.repositories.qa_logs import QALogRepository
from app.schemas.chat import ChatRequest
from app.services.chat_service import ChatService
from app.services.config_service import ConfigService
from app.services.document_service import DocumentService


@pytest.fixture
def chat_stack(tmp_path: Path):
    """构造流式聊天所需的最小服务栈."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    vector_store = InMemoryVectorStore()
    document_service = DocumentService(DocumentRepository(database), vector_store)
    chat_service = ChatService(
        vector_store=vector_store,
        sessions=ChatSessionRepository(database),
        logs=QALogRepository(database),
        config_service=ConfigService(ProviderConfigRepository(database)),
        provider_factory=ProviderFactory(),
    )
    return document_service, chat_service


def test_stream_emits_delta_and_done(chat_stack):
    """流式问答应先输出 delta, 最后输出 done 事件."""
    document_service, chat_service = chat_stack
    document_service.upload("guide.txt", b"Streaming returns small chunks.")

    events = list(chat_service.stream(ChatRequest(question="streaming?")))

    assert any("event: delta" in event for event in events)
    assert events[-1].startswith("event: done")


def test_stream_uses_model_even_without_document_context(chat_stack):
    """没有检索到文档时, 流式问答也应交给模型基于 prompt 决定如何回答."""
    _document_service, chat_service = chat_stack

    events = list(chat_service.stream(ChatRequest(question="hello?")))

    joined_events = "".join(events)
    assert "Fake " in joined_events
    assert "hello? " in joined_events


def test_stream_normalizes_ascii_provider_errors(chat_stack):
    """流式问答遇到编码异常时, 应返回稳定可读的 error 事件."""
    _document_service, chat_service = chat_stack

    class BrokenModel:
        def invoke(self, _messages):
            return ""

        def stream(self, _messages):
            raise UnicodeEncodeError("ascii", "中文问题", 0, 2, "ordinal not in range(128)")

    chat_service.provider_factory = _ProviderFactoryStub(BrokenModel())

    events = list(chat_service.stream(ChatRequest(question="请总结这份文档")))

    assert any("event: error" in event for event in events)
    assert any("不支持中文" in event for event in events)


class _ProviderFactoryStub:
    def __init__(self, model) -> None:
        self.model = model

    def create_chat_model(self, _config):
        return self.model
