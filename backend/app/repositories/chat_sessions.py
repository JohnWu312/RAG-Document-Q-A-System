"""会话仓储, 负责多轮聊天会话和消息持久化."""

from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.repositories.database import Database
from app.repositories.documents import utc_now


@dataclass(frozen=True)
class ChatSessionRecord:
    """数据库中的会话记录."""
    id: str
    title: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ChatMessageRecord:
    """数据库中的单条消息记录."""
    id: str
    session_id: str
    role: str
    content: str
    created_at: datetime


def _session_from_row(row) -> ChatSessionRecord:
    """把 SQLite 行对象转换成会话记录."""
    return ChatSessionRecord(
        id=row["id"],
        title=row["title"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _message_from_row(row) -> ChatMessageRecord:
    """把 SQLite 行对象转换成消息记录."""
    return ChatMessageRecord(
        id=row["id"],
        session_id=row["session_id"],
        role=row["role"],
        content=row["content"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


class ChatSessionRepository:
    """封装会话创建、消息写入和最近消息查询."""
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_session(self, title: str | None = None) -> ChatSessionRecord:
        """创建一个新的聊天会话."""
        session_id = str(uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_sessions (id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (session_id, title, now, now),
            )
            row = connection.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return _session_from_row(row)

    def get_session(self, session_id: str) -> ChatSessionRecord | None:
        """按 ID 查询会话是否存在."""
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
            ).fetchone()
        return _session_from_row(row) if row else None

    def add_message(self, session_id: str, role: str, content: str) -> ChatMessageRecord:
        """为指定会话追加一条消息, 并刷新会话更新时间."""
        message_id = str(uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_messages (id, session_id, role, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (message_id, session_id, role, content, now),
            )
            connection.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
            row = connection.execute(
                "SELECT * FROM chat_messages WHERE id = ?", (message_id,)
            ).fetchone()
        return _message_from_row(row)

    def recent_messages(self, session_id: str, limit: int) -> list[ChatMessageRecord]:
        """返回最近 N 条消息, 顺序仍按时间正序排列方便直接拼接上下文."""
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM (
                    SELECT * FROM chat_messages
                    WHERE session_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                ) ORDER BY created_at ASC
                """,
                (session_id, limit),
            ).fetchall()
        return [_message_from_row(row) for row in rows]
