"""仓储层测试."""

from pathlib import Path

import pytest

from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.repositories.provider_config import ProviderConfigRepository
from app.repositories.qa_logs import QALogRepository


@pytest.fixture
def database(tmp_path: Path):
    """为仓储测试准备一个临时 SQLite 数据库."""
    db = Database(tmp_path / "test.db")
    db.initialize()
    return db


def test_document_repository_persists_document_and_chunks(database):
    """文档仓储应能保存文档和对应 chunks."""
    documents = DocumentRepository(database)
    doc = documents.create_document(
        filename="guide.md",
        format="md",
        size_bytes=42,
        content_hash="hash-1",
        parse_status="ready",
    )
    documents.add_chunks(doc.id, ["first chunk", "second chunk"])

    assert documents.get_document(doc.id).filename == "guide.md"
    assert len(documents.list_chunks(doc.id)) == 2


def test_delete_document_soft_deletes_document_and_chunks(database):
    """删除文档后, 文档和 chunks 都不应再被查到."""
    documents = DocumentRepository(database)
    doc = documents.create_document("a.txt", "txt", 1, "hash", "ready")
    documents.add_chunks(doc.id, ["chunk"])

    documents.delete_document(doc.id)

    assert documents.get_document(doc.id) is None
    assert documents.list_chunks(doc.id) == []


def test_provider_config_replaces_active_config(database):
    """新的配置保存后应替换旧的激活配置."""
    repo = ProviderConfigRepository(database)
    repo.save_active("fake", "fake-chat", None, {})
    repo.save_active("openai", "gpt-compatible", "http://x", {})

    config = repo.get_active()
    assert config.provider_type == "openai"
    assert config.model == "gpt-compatible"


def test_chat_session_repository_returns_recent_messages(database):
    """最近消息查询应返回最后 N 条, 且顺序保持正序."""
    repo = ChatSessionRepository(database)
    session = repo.create_session()
    repo.add_message(session.id, "user", "one")
    repo.add_message(session.id, "assistant", "two")
    repo.add_message(session.id, "user", "three")

    messages = repo.recent_messages(session.id, limit=2)

    assert [message.content for message in messages] == ["two", "three"]


def test_qa_log_repository_persists_log(database):
    """日志仓储应能保存并读回问答日志."""
    sessions = ChatSessionRepository(database)
    logs = QALogRepository(database)
    session = sessions.create_session()

    log = logs.create_log(
        session_id=session.id,
        question="What is RAG?",
        answer="RAG uses retrieved context.",
        citations=[],
        provider_type="fake",
        model="fake-chat",
        latency_ms=12,
        error=None,
    )

    assert logs.list_logs()[0].id == log.id
