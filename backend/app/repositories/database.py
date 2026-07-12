"""SQLite 基础访问层, 负责连接管理和建表初始化."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """提供带自动提交/回滚的数据库连接上下文."""

        # 创建目标文件目录 .data/app.db
        self.path.parent.mkdir(parents=True, exist_ok=True)

        # 连接数据库, 不存在则创建空db文件
        connection = sqlite3.connect(self.path)

        # 开启行映射, 查询结果可以 `row["字段名"]` 取值, 不用数字下标, 方便转 JSON 返回前端
        connection.row_factory = sqlite3.Row

        # 开启外键约束
        connection.execute("PRAGMA foreign_keys = ON")

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """启动时创建本项目需要的全部业务表."""
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    format TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    parse_status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    deleted_at TEXT
                );

                CREATE TABLE IF NOT EXISTS document_chunks (
                    id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (document_id) REFERENCES documents(id)
                );

                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
                );

                CREATE TABLE IF NOT EXISTS provider_configs (
                    id TEXT PRIMARY KEY,
                    provider_type TEXT NOT NULL,
                    model TEXT NOT NULL,
                    base_url TEXT,
                    extra_json TEXT NOT NULL DEFAULT '{}',
                    is_active INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS qa_logs (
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

                CREATE TABLE IF NOT EXISTS embedding_configs (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    model TEXT NOT NULL,
                    base_url TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(qa_logs)")}
            if "trace_json" not in columns:
                connection.execute("ALTER TABLE qa_logs ADD COLUMN trace_json TEXT")
