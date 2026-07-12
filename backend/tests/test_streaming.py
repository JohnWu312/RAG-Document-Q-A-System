"""聊天流式输出测试."""

import json
from pathlib import Path

import pytest
from conftest import FakeEmbeddingGate, FakeProviderFactory, FakeVectorStore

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
def chat_stack(tmp_path: Path):
    """构造流式聊天所需的最小服务栈."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    vector_store = FakeVectorStore()
    document_service = DocumentService(
        DocumentRepository(database),
        vector_store,
        FakeEmbeddingGate(),
    )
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
    assert "Test " in joined_events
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


def test_stream_success_persists_trace_with_exact_messages(chat_stack):
    """SSE 成功时应保存与实际模型调用一致的输入和完整输出."""
    _document_service, chat_service = chat_stack

    class RecordingModel:
        messages = None

        def invoke(self, _messages):
            return ""

        def stream(self, messages):
            self.messages = messages
            yield "partial "
            yield "answer"

    model = RecordingModel()
    chat_service.provider_factory = _ProviderFactoryStub(model)

    events = list(chat_service.stream(ChatRequest(question="stream trace")))
    done = _event_payload(events, "done")
    log = chat_service.logs.get_log(done["log_id"])

    assert log.trace["messages"] == model.messages
    assert log.trace["model_output"] == "partial answer"
    assert log.trace["error"] is None


def test_stream_failure_persists_partial_output_and_returns_safe_log_id(chat_stack):
    """SSE 中途失败时应保存部分输出, 并在脱敏 error 事件中返回 log_id."""
    _document_service, chat_service = chat_stack
    secret = "sk-stream-secret"
    chat_service.config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="openai",
            model="stream-model",
            api_key=secret,
        )
    )

    class PartiallyBrokenModel:
        messages = None

        def invoke(self, _messages):
            return ""

        def stream(self, messages):
            self.messages = messages
            yield "partial output"
            raise RuntimeError(f"stream rejected API key {secret}")

    model = PartiallyBrokenModel()
    chat_service.provider_factory = _ProviderFactoryStub(model)

    events = list(chat_service.stream(ChatRequest(question="stream failure")))
    error = _event_payload(events, "error")
    log = chat_service.logs.get_log(error["log_id"])

    assert secret not in json.dumps(error)
    assert secret not in json.dumps(log.trace)
    assert log.trace["messages"] == model.messages
    assert log.trace["model_output"] == "partial output"
    assert log.trace["error"] == "模型调用失败"
    assert "stream rejected" not in log.trace["error"]


def _event_payload(events: list[str], event_name: str) -> dict:
    event = next(item for item in events if item.startswith(f"event: {event_name}"))
    return json.loads(event.split("data: ", maxsplit=1)[1])


class _ProviderFactoryStub:
    def __init__(self, model) -> None:
        self.model = model

    def create_chat_model(self, _config):
        return self.model
