"""Provider 配置仓储, 负责保存当前生效的非敏感模型配置."""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.repositories.database import Database
from app.repositories.documents import utc_now


@dataclass(frozen=True)
class ProviderConfigRecord:
    """数据库中的 provider 配置记录."""

    id: str
    provider_type: str
    model: str
    base_url: str | None
    extra: dict
    updated_at: datetime


def _config_from_row(row) -> ProviderConfigRecord:
    """把 SQLite 行对象转换成 provider 配置记录."""
    return ProviderConfigRecord(
        id=row["id"],
        provider_type=row["provider_type"],
        model=row["model"],
        base_url=row["base_url"],
        extra=json.loads(row["extra_json"] or "{}"),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


class ProviderConfigRepository:
    """封装 provider 配置的读取和激活切换逻辑."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def get_active(self) -> ProviderConfigRecord | None:
        """读取当前激活配置, 没有配置时返回 None."""
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM provider_configs WHERE is_active = 1 ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
        return _config_from_row(row) if row else None

    def save_active(
        self,
        provider_type: str,
        model: str,
        base_url: str | None,
        extra: dict,
    ) -> ProviderConfigRecord:
        """把新配置保存为唯一激活配置, 同时停用旧配置."""
        config_id = str(uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute("UPDATE provider_configs SET is_active = 0")
            connection.execute(
                """
                INSERT INTO provider_configs
                (id, provider_type, model, base_url, extra_json, is_active, updated_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    config_id,
                    provider_type,
                    model,
                    base_url,
                    json.dumps(extra),
                    now,
                ),
            )
            row = connection.execute(
                "SELECT * FROM provider_configs WHERE id = ?", (config_id,)
            ).fetchone()
        return _config_from_row(row)
