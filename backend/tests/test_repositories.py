"""仓储层测试."""

import sqlite3
from pathlib import Path

import pytest

from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.repositories.embedding_config import EmbeddingConfigRepository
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


def test_qa_log_repository_round_trips_trace_without_loading_it_in_list(database):
    """日志详情应解码 trace, 列表记录仍保持轻量."""
    sessions = ChatSessionRepository(database)
    logs = QALogRepository(database)
    session = sessions.create_session()
    trace = {
        "retrieval_query": "What is RAG?",
        "retrieved_chunks": [],
        "messages": [{"role": "user", "content": "What is RAG?"}],
        "model_output": "RAG uses context.",
        "provider": {"type": "local", "model": "test-chat"},
        "latency_ms": 8,
        "error": None,
    }

    created = logs.create_log(
        session_id=session.id,
        question="What is RAG?",
        answer="RAG uses context.",
        citations=[],
        provider_type="local",
        model="test-chat",
        latency_ms=8,
        error=None,
        trace=trace,
    )

    assert created.trace == trace
    assert logs.get_log(created.id).trace == trace
    assert not hasattr(logs.list_logs()[0], "trace")


def test_database_adds_trace_column_without_losing_existing_logs(database):
    database.initialize()
    with database.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(qa_logs)")}
    assert "trace_json" in columns


def test_database_migrates_real_legacy_qa_logs_without_losing_rows(tmp_path):
    """旧 qa_logs 表没有 trace_json 时, 初始化应保留历史行并补列."""
    database_path = tmp_path / "legacy.db"
    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE chat_sessions (
                id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE qa_logs (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT,
                citations_json TEXT NOT NULL DEFAULT '[]',
                provider_type TEXT,
                model TEXT,
                latency_ms INTEGER,
                created_at TEXT NOT NULL,
                error TEXT,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
            );
            INSERT INTO chat_sessions
            (id, title, created_at, updated_at)
            VALUES ('legacy-session', 'legacy', '2026-07-01T00:00:00+00:00', '2026-07-01T00:00:00+00:00');
            INSERT INTO qa_logs
            (id, session_id, question, answer, citations_json, provider_type, model,
             latency_ms, created_at, error)
            VALUES
            ('legacy-log', 'legacy-session', 'old question', 'old answer', '[]',
             'local', 'old-model', 12, '2026-07-01T00:00:00+00:00', NULL);
            """
        )

    database = Database(database_path)
    database.initialize()

    with database.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(qa_logs)")}
        row_count = connection.execute("SELECT COUNT(*) FROM qa_logs").fetchone()[0]
    historical = QALogRepository(database).get_log("legacy-log")

    assert "trace_json" in columns
    assert row_count == 1
    assert historical is not None
    assert historical.question == "old question"
    assert historical.answer == "old answer"
    assert historical.trace is None


def test_embedding_config_repository_round_trip(database):
    repository = EmbeddingConfigRepository(database)

    saved = repository.save_active("embedding-3", "https://open.bigmodel.cn/api/paas/v4/")

    assert repository.get_active() == saved
