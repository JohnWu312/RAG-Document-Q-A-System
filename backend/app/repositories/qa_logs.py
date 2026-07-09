"""问答日志仓储, 负责保存和查询问答执行记录."""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.repositories.database import Database
from app.repositories.documents import utc_now


@dataclass(frozen=True)
class QALogRecord:
    """数据库中的问答日志记录."""
    id: str
    session_id: str
    question: str
    answer: str | None
    citations: list[dict]
    provider_type: str | None
    model: str | None
    latency_ms: int | None
    created_at: datetime
    error: str | None


def _log_from_row(row) -> QALogRecord:
    """把 SQLite 行对象转换成问答日志记录."""
    return QALogRecord(
        id=row["id"],
        session_id=row["session_id"],
        question=row["question"],
        answer=row["answer"],
        citations=json.loads(row["citations_json"] or "[]"),
        provider_type=row["provider_type"],
        model=row["model"],
        latency_ms=row["latency_ms"],
        created_at=datetime.fromisoformat(row["created_at"]),
        error=row["error"],
    )


class QALogRepository:
    """封装问答日志写入和列表查询."""
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_log(
        self,
        session_id: str,
        question: str,
        answer: str | None,
        citations: list[dict],
        provider_type: str | None,
        model: str | None,
        latency_ms: int | None,
        error: str | None,
    ) -> QALogRecord:
        """保存一次问答的完整执行结果, 包括错误信息."""
        log_id = str(uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO qa_logs
                (id, session_id, question, answer, citations_json, provider_type, model, latency_ms, created_at, error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log_id,
                    session_id,
                    question,
                    answer,
                    json.dumps(citations),
                    provider_type,
                    model,
                    latency_ms,
                    now,
                    error,
                ),
            )
            row = connection.execute("SELECT * FROM qa_logs WHERE id = ?", (log_id,)).fetchone()
        return _log_from_row(row)

    def list_logs(self) -> list[QALogRecord]:
        """按创建时间倒序返回日志列表."""
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM qa_logs ORDER BY created_at DESC"
            ).fetchall()
        return [_log_from_row(row) for row in rows]
