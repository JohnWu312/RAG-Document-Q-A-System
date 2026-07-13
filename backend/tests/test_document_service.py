"""文档服务层测试."""

from io import BytesIO
from pathlib import Path
from threading import Event, Thread

import pytest
from conftest import FakeEmbeddingGate, FakeVectorStore
from docx import Document as WordDocument

from app.core.errors import (
    DocumentNotFound,
    InvalidDocumentFormat,
    InvalidEmbeddingConfig,
    ProviderInvocationError,
)
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.services.document_service import DocumentService


@pytest.fixture
def document_service(tmp_path: Path):
    """构造带内存索引的文档服务."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    return DocumentService(documents, FakeVectorStore(), FakeEmbeddingGate())


def test_upload_markdown_creates_document_and_chunks(document_service):
    """上传 Markdown 后应生成文档记录和切片."""
    doc = document_service.upload("guide.md", b"# Title\n\nRAG means retrieval.")

    assert doc.filename == "guide.md"
    assert doc.format == "md"
    assert doc.parse_status == "ready"
    assert document_service.list_documents()[0].id == doc.id


def test_upload_docx_indexes_extracted_text(document_service):
    """Word 段落文本应进入分块并交给向量存储建立索引."""
    word_document = WordDocument()
    word_document.add_paragraph("DOCX retrieval content")
    content = BytesIO()
    word_document.save(content)

    document = document_service.upload("guide.docx", content.getvalue())

    assert document.format == "docx"
    assert [chunk.content for chunk in document_service.vector_store.chunks] == ["DOCX retrieval content"]


def test_initialize_default_documents_reads_files_and_reuses_matching_documents(tmp_path):
    """默认示例应从文件读取, 重复初始化时复用已有文档."""
    default_documents_dir = tmp_path / "example"
    default_documents_dir.mkdir()
    (default_documents_dir / "小米Mimo CodingPlan.md").write_text("# 小米\n\n向量检索示例。", encoding="utf-8")
    database = Database(tmp_path / "test.db")
    database.initialize()
    service = DocumentService(
        DocumentRepository(database),
        FakeVectorStore(),
        FakeEmbeddingGate(),
        default_documents_dir=default_documents_dir,
    )

    initialized = service.initialize_default_documents()
    initial_ids = {document.filename: document.id for document in initialized}

    repeated = service.initialize_default_documents()

    assert [document.filename for document in initialized] == [
        "小米Mimo CodingPlan.md",
    ]
    assert {document.filename: document.id for document in repeated} == initial_ids
    assert len(service.list_documents()) == 1
    assert all(service.get_document(document.id).chunks for document in repeated)


def test_upload_rejects_invalid_pdf(document_service):
    """损坏的 PDF 文件应在写入任何索引前被拒绝."""
    with pytest.raises(InvalidDocumentFormat):
        document_service.upload("guide.pdf", b"%PDF")


def test_upload_rejects_empty_content(document_service):
    """空内容文件应被拒绝."""
    with pytest.raises(InvalidDocumentFormat):
        document_service.upload("empty.txt", b"")


def test_upload_requires_verified_embedding_before_any_persistence(tmp_path):
    """未验证 Embedding 时, 上传不得写入 SQLite 或向量索引."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    vector_store = FakeVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate(verified=False))

    with pytest.raises(InvalidEmbeddingConfig) as exc_info:
        service.upload("guide.md", b"# RAG\nVerified embeddings are required.")

    assert exc_info.value.code == "invalid_embedding_config"
    assert documents.list_documents() == []
    assert documents.list_chunks() == []
    assert vector_store.chunks == []


def test_document_service_requires_embedding_gate_dependency(tmp_path):
    """文档服务构造时必须显式注入 Embedding 验证门禁."""
    database = Database(tmp_path / "test.db")
    database.initialize()

    with pytest.raises(TypeError):
        DocumentService(DocumentRepository(database), FakeVectorStore())


def test_upload_compensates_partial_vector_and_sqlite_writes(tmp_path):
    """向量写入中途失败时, 上传必须清理向量和新建的 SQLite 数据."""

    class PartiallyFailingVectorStore(FakeVectorStore):
        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            super().index_chunks(document_id, filename, chunks)
            raise RuntimeError("chroma write failed")

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    vector_store = PartiallyFailingVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.upload("guide.txt", b"RAG uses retrieved context.")

    assert str(exc_info.value) == "Document indexing failed"
    assert documents.list_documents() == []
    assert documents.list_chunks() == []
    assert vector_store.chunks == []
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0] == 0


def test_upload_preserves_sqlite_recovery_source_when_vector_cleanup_fails(tmp_path):
    """索引失败且向量 cleanup 也失败时必须保留 SQLite source 并标记明确失败态."""

    class CleanupFailingVectorStore(FakeVectorStore):
        cleanup_must_fail = False

        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            super().index_chunks(document_id, filename, chunks)
            self.cleanup_must_fail = True
            raise RuntimeError("index failed api_key=embedding-secret")

        def delete_document(self, document_id: str) -> None:
            if self.cleanup_must_fail:
                raise RuntimeError("cleanup failed api_key=embedding-secret")
            super().delete_document(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    vector_store = CleanupFailingVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.upload("guide.txt", b"RAG uses retrieved context.")

    saved_documents = documents.list_documents()
    assert str(exc_info.value) == "Document indexing failed"
    assert "embedding-secret" not in str(exc_info.value)
    assert len(saved_documents) == 1
    assert saved_documents[0].parse_status == "index_error"
    assert documents.list_chunks(saved_documents[0].id)


def test_upload_does_not_cleanup_vectors_when_failure_status_cannot_be_persisted(tmp_path):
    """无法先持久化 index_error 时不得继续 cleanup/purge, 以免破坏恢复依据."""

    class StatusFailingRepository(DocumentRepository):
        def update_parse_status(self, document_id: str, parse_status: str) -> None:
            raise RuntimeError("status update failed password=database-secret")

    class TrackingCleanupVectorStore(FakeVectorStore):
        index_failed = False

        def __init__(self) -> None:
            super().__init__()
            self.cleanup_calls = 0

        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            super().index_chunks(document_id, filename, chunks)
            self.index_failed = True
            raise RuntimeError("index failed api_key=embedding-secret")

        def delete_document(self, document_id: str) -> None:
            if self.index_failed:
                self.cleanup_calls += 1
            super().delete_document(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = StatusFailingRepository(database)
    vector_store = TrackingCleanupVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.upload("guide.txt", b"RAG uses retrieved context.")

    saved_documents = documents.list_documents()
    assert str(exc_info.value) == "Document indexing failed"
    assert "database-secret" not in str(exc_info.value)
    assert vector_store.cleanup_calls == 0
    assert len(saved_documents) == 1
    assert documents.list_chunks(saved_documents[0].id)
    assert vector_store.chunks


def test_upload_holds_document_lock_from_sqlite_creation_through_vector_index(tmp_path):
    """SQLite document/chunks 一旦可见, delete 必须等 upload 向量步骤完成后再执行."""

    class BlockingChunkRepository(DocumentRepository):
        def __init__(self, database: Database) -> None:
            super().__init__(database)
            self.chunks_created = Event()
            self.allow_upload = Event()
            self.delete_entered = Event()
            self.created_document_id: str | None = None

        def add_chunks(self, document_id: str, chunks: list[str]):
            records = super().add_chunks(document_id, chunks)
            self.created_document_id = document_id
            self.chunks_created.set()
            assert self.allow_upload.wait(5)
            return records

        def delete_document(self, document_id: str) -> None:
            self.delete_entered.set()
            super().delete_document(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = BlockingChunkRepository(database)
    vector_store = FakeVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    failures: dict[str, BaseException] = {}
    delete_attempting = Event()

    def upload() -> None:
        try:
            service.upload("guide.txt", b"RAG uses retrieved context.")
        except BaseException as exc:
            failures["upload"] = exc

    def delete() -> None:
        assert documents.created_document_id is not None
        delete_attempting.set()
        try:
            service.delete_document(documents.created_document_id)
        except BaseException as exc:
            failures["delete"] = exc

    upload_thread = Thread(target=upload)
    delete_thread = Thread(target=delete)
    upload_thread.start()
    assert documents.chunks_created.wait(5)
    delete_thread.start()
    assert delete_attempting.wait(5)
    delete_entered_before_upload_release = documents.delete_entered.wait(1)
    documents.allow_upload.set()
    upload_thread.join(5)
    delete_thread.join(5)

    assert not upload_thread.is_alive()
    assert not delete_thread.is_alive()
    assert not delete_entered_before_upload_release
    assert failures == {}
    assert documents.get_document(documents.created_document_id) is None
    assert vector_store.chunks == []


def test_delete_document_removes_document_and_index(document_service):
    """删除文档后, 文档详情应不可再读到."""
    doc = document_service.upload("guide.txt", b"hello world")
    document_service.delete_document(doc.id)

    assert document_service.get_document(doc.id) is None
    assert document_service.vector_store.chunks == []


def test_delete_missing_document_raises_not_found(document_service):
    """删除不存在的文档时应返回稳定的 404 业务错误."""
    with pytest.raises(DocumentNotFound):
        document_service.delete_document("missing-document")


def test_delete_preserves_sqlite_when_vector_deletion_fails(tmp_path):
    """Chroma 删除失败时, 不得先删除 SQLite 文档和 chunks."""

    class DeleteFailingVectorStore(FakeVectorStore):
        fail_delete = False

        def delete_document(self, document_id: str) -> None:
            if self.fail_delete:
                self.fail_delete = False
                super().delete_document(document_id)
                raise RuntimeError("chroma delete failed after partial deletion")
            super().delete_document(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    vector_store = DeleteFailingVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    document = service.upload("guide.txt", b"RAG uses retrieved context.")
    expected_chunk_ids = {chunk.id for chunk in documents.list_chunks(document.id)}
    vector_store.fail_delete = True

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.delete_document(document.id)

    assert str(exc_info.value) == "Document vector deletion failed"
    saved = documents.get_document(document.id)
    assert saved is not None
    assert saved.parse_status == "ready"
    assert documents.list_chunks(document.id)
    assert {chunk.chunk_id for chunk in vector_store.chunks} == expected_chunk_ids


def test_delete_restores_vectors_from_snapshot_when_sqlite_delete_fails(tmp_path):
    """向量删除成功但 SQLite 删除失败时, 必须用删除前 snapshot 恢复向量."""

    class DeleteFailingRepository(DocumentRepository):
        fail_delete = False

        def delete_document(self, document_id: str) -> None:
            if self.fail_delete:
                raise RuntimeError("sqlite delete failed password=database-secret")
            super().delete_document(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DeleteFailingRepository(database)
    vector_store = FakeVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    document = service.upload("guide.txt", b"RAG uses retrieved context.")
    expected_chunk_ids = {chunk.id for chunk in documents.list_chunks(document.id)}
    documents.fail_delete = True

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.delete_document(document.id)

    assert str(exc_info.value) == "Document deletion failed"
    assert "database-secret" not in str(exc_info.value)
    saved = documents.get_document(document.id)
    assert saved is not None
    assert saved.parse_status == "ready"
    assert {chunk.chunk_id for chunk in vector_store.chunks} == expected_chunk_ids


def test_delete_marks_sqlite_source_when_vector_restore_also_fails(tmp_path):
    """SQLite 删除和向量恢复都失败时, 至少保留 source 并标记 delete_error."""

    class DeleteFailingRepository(DocumentRepository):
        fail_delete = False

        def delete_document(self, document_id: str) -> None:
            if self.fail_delete:
                raise RuntimeError("sqlite delete failed password=database-secret")
            super().delete_document(document_id)

    class RestoreFailingVectorStore(FakeVectorStore):
        fail_restore = False

        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            if self.fail_restore:
                raise RuntimeError("restore failed api_key=embedding-secret")
            super().index_chunks(document_id, filename, chunks)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DeleteFailingRepository(database)
    vector_store = RestoreFailingVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    document = service.upload("guide.txt", b"RAG uses retrieved context.")
    documents.fail_delete = True
    vector_store.fail_restore = True

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.delete_document(document.id)

    saved = documents.get_document(document.id)
    assert str(exc_info.value) == "Document deletion failed"
    assert "database-secret" not in str(exc_info.value)
    assert "embedding-secret" not in str(exc_info.value)
    assert saved is not None
    assert saved.parse_status == "delete_error"
    assert documents.list_chunks(document.id)
    assert vector_store.chunks == []


def test_delete_does_not_touch_vectors_when_failure_status_cannot_be_persisted(tmp_path):
    """无法先写入 delete_error 时必须停止 delete, 保留 SQLite 和向量原状."""

    class StatusFailingRepository(DocumentRepository):
        fail_status = False

        def update_parse_status(self, document_id: str, parse_status: str) -> None:
            if self.fail_status:
                raise RuntimeError("status update failed password=database-secret")
            super().update_parse_status(document_id, parse_status)

    class TrackingDeleteVectorStore(FakeVectorStore):
        track_delete = False

        def __init__(self) -> None:
            super().__init__()
            self.delete_calls = 0

        def delete_document(self, document_id: str) -> None:
            if self.track_delete:
                self.delete_calls += 1
            super().delete_document(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = StatusFailingRepository(database)
    vector_store = TrackingDeleteVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    document = service.upload("guide.txt", b"RAG uses retrieved context.")
    documents.fail_status = True
    vector_store.track_delete = True

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.delete_document(document.id)

    assert str(exc_info.value) == "Document deletion failed"
    assert "database-secret" not in str(exc_info.value)
    assert vector_store.delete_calls == 0
    assert documents.get_document(document.id) is not None
    assert documents.list_chunks(document.id)
    assert vector_store.chunks


def test_delete_and_rebuild_for_one_document_share_the_sqlite_lifecycle_lock(tmp_path):
    """delete 的向量步骤到 SQLite 步骤之间不能插入同文档 rebuild."""

    class BlockingDeleteRepository(DocumentRepository):
        def __init__(self, database: Database) -> None:
            super().__init__(database)
            self.delete_started = Event()
            self.allow_delete = Event()

        def delete_document(self, document_id: str) -> None:
            self.delete_started.set()
            assert self.allow_delete.wait(5)
            super().delete_document(document_id)

    class TrackingVectorStore(FakeVectorStore):
        track_rebuild = False

        def __init__(self) -> None:
            super().__init__()
            self.rebuild_indexed = Event()

        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            if self.track_rebuild:
                self.rebuild_indexed.set()
            super().index_chunks(document_id, filename, chunks)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = BlockingDeleteRepository(database)
    vector_store = TrackingVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    document = service.upload("guide.txt", b"RAG uses retrieved context.")
    vector_store.track_rebuild = True
    failures: dict[str, BaseException] = {}
    rebuild_attempting = Event()

    def delete() -> None:
        try:
            service.delete_document(document.id)
        except BaseException as exc:
            failures["delete"] = exc

    def rebuild() -> None:
        rebuild_attempting.set()
        try:
            service.rebuild_document(document.id)
        except BaseException as exc:
            failures["rebuild"] = exc

    delete_thread = Thread(target=delete)
    rebuild_thread = Thread(target=rebuild)
    delete_thread.start()
    assert documents.delete_started.wait(5)
    rebuild_thread.start()
    assert rebuild_attempting.wait(5)
    rebuild_entered_before_sqlite_delete = vector_store.rebuild_indexed.wait(1)
    documents.allow_delete.set()
    delete_thread.join(5)
    rebuild_thread.join(5)

    assert not rebuild_entered_before_sqlite_delete
    assert "delete" not in failures
    assert isinstance(failures.get("rebuild"), DocumentNotFound)
    assert documents.get_document(document.id) is None
    assert vector_store.chunks == []


def test_rebuild_document_uses_current_sqlite_chunks(document_service):
    """单文档重建应读取当前 SQLite chunks 并替换向量记录."""
    document = document_service.upload("guide.txt", b"RAG uses retrieved context.")
    expected_chunks = document_service.documents.list_chunks(document.id)
    document_service.vector_store.delete_document(document.id)

    result = document_service.rebuild_document(document.id)

    assert result.document_id == document.id
    assert result.status == "rebuilt"
    assert [chunk.chunk_id for chunk in document_service.vector_store.chunks] == [
        chunk.id for chunk in expected_chunks
    ]
    assert [chunk.content for chunk in document_service.vector_store.chunks] == [
        chunk.content for chunk in expected_chunks
    ]


@pytest.mark.parametrize("failed_status", ["index_error", "delete_error"])
def test_rebuild_document_marks_recovered_document_ready(document_service, failed_status):
    """从可恢复失败态成功 rebuild 后必须重新标记 ready, 供前端和检索使用."""
    document = document_service.upload("guide.txt", b"RAG uses retrieved context.")
    document_service.documents.update_parse_status(document.id, failed_status)

    document_service.rebuild_document(document.id)

    recovered = document_service.documents.get_document(document.id)
    assert recovered is not None
    assert recovered.parse_status == "ready"


def test_rebuild_document_normalizes_vector_errors(tmp_path):
    """单文档重建不得把底层连接信息或 API Key 暴露给调用方."""

    class RebuildFailingVectorStore(FakeVectorStore):
        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            raise RuntimeError("connection failed api_key=embedding-secret")

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    document = documents.create_document("guide.txt", "txt", 5, "hash", "ready")
    documents.add_chunks(document.id, ["sqlite source"])
    service = DocumentService(documents, RebuildFailingVectorStore(), FakeEmbeddingGate())

    with pytest.raises(ProviderInvocationError) as exc_info:
        service.rebuild_document(document.id)

    assert str(exc_info.value) == "Document indexing failed"
    assert "embedding-secret" not in str(exc_info.value)


def test_rebuild_all_continues_after_each_document_failure(tmp_path):
    """全量重建应逐文档继续执行, 并分别返回成功 ID 和失败原因."""

    class SelectivelyFailingVectorStore(FakeVectorStore):
        def __init__(self) -> None:
            super().__init__()
            self.failed_document_ids: set[str] = set()

        def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
            if document_id in self.failed_document_ids:
                raise RuntimeError("selected chroma failure api_key=embedding-secret")
            super().index_chunks(document_id, filename, chunks)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    vector_store = SelectivelyFailingVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    succeeded = service.upload("success.txt", b"success document")
    failed = service.upload("failed.txt", b"failed document")
    vector_store.failed_document_ids.add(failed.id)
    documents.update_parse_status(succeeded.id, "index_error")
    documents.update_parse_status(failed.id, "delete_error")

    result = service.rebuild_all()

    assert result.succeeded_document_ids == [succeeded.id]
    assert result.failed_documents == {failed.id: "Document indexing failed"}
    assert "embedding-secret" not in result.failed_documents[failed.id]
    assert documents.get_document(succeeded.id).parse_status == "ready"
    assert documents.get_document(failed.id).parse_status == "delete_error"


def test_rebuild_all_continues_after_sqlite_chunk_read_failure(tmp_path):
    """SQLite chunk 读取失败时, 全量重建应记录安全摘要并继续后续文档."""

    class ChunkReadFailingRepository(DocumentRepository):
        failed_document_id: str | None = None

        def list_chunks(self, document_id: str | None = None):
            if document_id == self.failed_document_id:
                raise RuntimeError("sqlite read failed password=database-secret")
            return super().list_chunks(document_id)

    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = ChunkReadFailingRepository(database)
    vector_store = FakeVectorStore()
    service = DocumentService(documents, vector_store, FakeEmbeddingGate())
    failed = service.upload("failed.txt", b"failed document")
    succeeded = service.upload("success.txt", b"success document")
    vector_store.chunks = []
    documents.failed_document_id = failed.id

    result = service.rebuild_all()

    assert result.succeeded_document_ids == [succeeded.id]
    assert result.failed_documents == {failed.id: "Document rebuild failed"}
    assert "database-secret" not in result.failed_documents[failed.id]
    assert {chunk.document_id for chunk in vector_store.chunks} == {succeeded.id}
