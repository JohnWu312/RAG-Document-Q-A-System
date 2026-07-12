"""文档仓储, 负责文档元数据和 chunks 的持久化."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from app.repositories.database import Database


def utc_now() -> str:
    """统一生成 UTC 时间字符串, 便于 SQLite 持久化和排序."""
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class DocumentRecord:
    """数据库中的文档记录对象."""
    id: str
    filename: str
    format: str
    size_bytes: int
    content_hash: str
    parse_status: str
    created_at: datetime


@dataclass(frozen=True)
class ChunkRecord:
    """数据库中的文本切片记录对象."""
    id: str
    document_id: str
    chunk_index: int
    content: str
    metadata_json: str
    created_at: datetime


def _document_from_row(row) -> DocumentRecord:
    """把 SQLite 行对象转换成文档记录."""
    return DocumentRecord(
        id=row["id"],
        filename=row["filename"],
        format=row["format"],
        size_bytes=row["size_bytes"],
        content_hash=row["content_hash"],
        parse_status=row["parse_status"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _chunk_from_row(row) -> ChunkRecord:
    """把 SQLite 行对象转换成 chunk 记录."""
    return ChunkRecord(
        id=row["id"],
        document_id=row["document_id"],
        chunk_index=row["chunk_index"],
        content=row["content"],
        metadata_json=row["metadata_json"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


class DocumentRepository:
    """封装 documents 和 document_chunks 两张表的访问逻辑."""
    def __init__(self, database: Database) -> None:
        self.database = database

    def create_document(
        self,
        filename: str,
        format: str,
        size_bytes: int,
        content_hash: str,
        parse_status: str,
        document_id: str | None = None,
    ) -> DocumentRecord:
        """创建文档元数据记录."""
        document_id = document_id or str(uuid4())
        created_at = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO documents
                (id, filename, format, size_bytes, content_hash, parse_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (document_id, filename, format, size_bytes, content_hash, parse_status, created_at),
            )
        return self.get_document(document_id)  # type: ignore[return-value]

    def list_documents(self) -> list[DocumentRecord]:
        """按创建时间倒序列出所有未删除文档."""
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM documents WHERE deleted_at IS NULL ORDER BY created_at DESC"
            ).fetchall()
        return [_document_from_row(row) for row in rows]

    def get_document(self, document_id: str) -> DocumentRecord | None:
        """按 ID 获取单个未删除文档."""
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM documents WHERE id = ? AND deleted_at IS NULL",
                (document_id,),
            ).fetchone()
        return _document_from_row(row) if row else None

    def delete_document(self, document_id: str) -> None:
        """软删除文档, 并移除其对应 chunks."""
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE documents SET deleted_at = ? WHERE id = ?",
                (utc_now(), document_id),
            )
            connection.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))

    def update_parse_status(self, document_id: str, parse_status: str) -> None:
        """在单个 SQLite 事务内更新文档处理状态."""
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE documents SET parse_status = ? WHERE id = ? AND deleted_at IS NULL",
                (parse_status, document_id),
            )

    def purge_document(self, document_id: str) -> None:
        """彻底清理失败上传产生的文档和 chunks."""
        with self.database.connect() as connection:
            connection.execute("DELETE FROM document_chunks WHERE document_id = ?", (document_id,))
            connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))

    def add_chunks(self, document_id: str, chunks: list[str]) -> list[ChunkRecord]:
        """为某个文档批量写入文本切片."""
        created: list[ChunkRecord] = []
        with self.database.connect() as connection:
            for index, content in enumerate(chunks):
                chunk_id = str(uuid4())
                created_at = utc_now()
                connection.execute(
                    """
                    INSERT INTO document_chunks
                    (id, document_id, chunk_index, content, metadata_json, created_at)
                    VALUES (?, ?, ?, ?, '{}', ?)
                    """,
                    (chunk_id, document_id, index, content, created_at),
                )
                row = connection.execute(
                    "SELECT * FROM document_chunks WHERE id = ?", (chunk_id,)
                ).fetchone()
                created.append(_chunk_from_row(row))
        return created

    def list_chunks(self, document_id: str | None = None) -> list[ChunkRecord]:
        """列出某个文档的 chunks, 或列出全部 chunks."""
        with self.database.connect() as connection:
            if document_id:
                rows = connection.execute(
                    """
                    SELECT * FROM document_chunks
                    WHERE document_id = ?
                    ORDER BY chunk_index ASC
                    """,
                    (document_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM document_chunks ORDER BY created_at ASC"
                ).fetchall()
        return [_chunk_from_row(row) for row in rows]
