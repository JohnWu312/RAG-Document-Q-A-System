"""Embedding 配置仓储, 只持久化非敏感的模型与 Base URL."""

from dataclasses import dataclass
from datetime import datetime

from app.repositories.database import Database
from app.repositories.documents import utc_now


@dataclass(frozen=True)
class EmbeddingConfigRecord:
    """数据库中的 Embedding 配置记录."""

    model: str
    base_url: str
    updated_at: datetime


def _config_from_row(row) -> EmbeddingConfigRecord:
    """将 SQLite 行对象转换成 Embedding 配置记录."""
    return EmbeddingConfigRecord(
        model=row["model"],
        base_url=row["base_url"],
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


class EmbeddingConfigRepository:
    """封装 Embedding 配置的读取和单条生效配置写入."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def get_active(self) -> EmbeddingConfigRecord | None:
        """读取当前生效的 Embedding 配置, 未配置时返回 None."""
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM embedding_configs WHERE id = 1").fetchone()
        return _config_from_row(row) if row else None

    def save_active(self, model: str, base_url: str) -> EmbeddingConfigRecord:
        """保存唯一生效的 Embedding 配置, 不写入 API key."""

        updated_at = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO embedding_configs (id, model, base_url, updated_at)
                VALUES (1, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    model = excluded.model,
                    base_url = excluded.base_url,
                    updated_at = excluded.updated_at
                """,
                (model, base_url, updated_at),
            )
            row = connection.execute("SELECT * FROM embedding_configs WHERE id = 1").fetchone()
        return _config_from_row(row)
