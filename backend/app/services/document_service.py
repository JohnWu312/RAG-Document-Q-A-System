"""文档服务, 负责上传校验、解析、切分和索引同步."""

import hashlib
from contextlib import suppress
from pathlib import Path
from typing import ClassVar, Protocol
from uuid import uuid4

from app.core.errors import (
    DocumentNotFound,
    InvalidDocumentFormat,
    ProviderInvocationError,
)
from app.rag.loaders import load_document
from app.rag.splitter import split_documents
from app.rag.vector_store import ChromaVectorStore
from app.repositories.documents import ChunkRecord, DocumentRepository
from app.schemas.documents import (
    DocumentChunkRead,
    DocumentDetail,
    DocumentRead,
    DocumentRebuildAllResponse,
    DocumentRebuildResponse,
)


class VerifiedEmbeddingGate(Protocol):
    """文档写入前所需的最小 Embedding 验证接口."""

    def require_verified_embedding(self) -> object:
        """验证当前进程是否持有已探测的 Embedding 配置."""
        ...


class DocumentService:
    """把文档管理相关的业务流程收敛在一处."""

    supported_formats: ClassVar[set[str]] = {"txt", "md", "pdf", "docx"}
    default_document_filenames: ClassVar[tuple[str, str]] = (
        "小米Mimo CodingPlan.md",
    )

    def __init__(
        self,
        documents: DocumentRepository,
        vector_store: ChromaVectorStore,
        embedding_gate: VerifiedEmbeddingGate,
        default_documents_dir: Path | None = None,
    ) -> None:
        self.documents = documents
        self.vector_store = vector_store
        self.embedding_gate = embedding_gate
        self.default_documents_dir = default_documents_dir

    def initialize_default_documents(self) -> list[DocumentRead]:
        """从仓库内的默认示例文件创建或重建可检索文档."""
        self._require_verified_embedding()
        if self.default_documents_dir is None:
            raise ProviderInvocationError("Default documents are unavailable")

        initialized: list[DocumentRead] = []
        for filename in self.default_document_filenames:
            path = self.default_documents_dir / filename
            try:
                content = path.read_bytes()
            except OSError as exc:
                raise ProviderInvocationError("Default documents are unavailable") from exc

            content_hash = hashlib.sha256(content).hexdigest()
            existing = next(
                (
                    document
                    for document in self.documents.list_documents()
                    if document.filename == filename and document.content_hash == content_hash
                ),
                None,
            )
            if existing is None:
                initialized.append(self.upload(filename, content))
                continue

            self.rebuild_document(existing.id)
            refreshed = self.documents.get_document(existing.id)
            if refreshed is None:
                raise ProviderInvocationError("Default document initialization failed")
            initialized.append(self._to_read(refreshed))
        return initialized

    def upload(self, filename: str, content: bytes) -> DocumentRead:
        """上传文档后, 同时完成持久化、切分和内存索引."""

        # 校验文档
        document_format = self._format_from_filename(filename)
        if document_format not in self.supported_formats:
            raise InvalidDocumentFormat("Only TXT, Markdown, PDF, and DOCX documents are supported")
        if not content.strip():
            raise InvalidDocumentFormat("Document content must not be empty")

        self._require_verified_embedding()

        # 解析和切分成功后再写 SQLite, 避免解析失败留下半成品.
        loaded = load_document(filename, content)
        split = split_documents(loaded)
        chunk_contents = [chunk.page_content for chunk in split if chunk.page_content.strip()]
        content_hash = hashlib.sha256(content).hexdigest()
        document_id = str(uuid4())
        with self.vector_store.document_lock(document_id):
            document = self.documents.create_document(
                filename=filename,
                format=document_format,
                size_bytes=len(content),
                content_hash=content_hash,
                parse_status="ready",
                document_id=document_id,
            )
            chunk_records = self.documents.add_chunks(document.id, chunk_contents)
            try:
                # 建立索引
                self.vector_store.index_chunks(document.id, filename, chunk_records)
            except Exception as exc:
                try:
                    self.documents.update_parse_status(document.id, "index_error")
                except Exception:
                    # 无法先记录失败状态时停止破坏性补偿, 保留 SQLite 和已写入向量供人工恢复.
                    raise ProviderInvocationError("Document indexing failed") from exc
                # 只有确认向量 cleanup 成功后才 purge SQLite, 否则保留 index_error source.
                cleanup_succeeded = True
                try:
                    self.vector_store.delete_document(document.id)
                except Exception:
                    cleanup_succeeded = False
                if cleanup_succeeded:
                    with suppress(Exception):
                        self.documents.purge_document(document.id)
                raise ProviderInvocationError("Document indexing failed") from exc
        return self._to_read(document)

    def list_documents(self) -> list[DocumentRead]:
        """返回对外可直接序列化的文档列表."""
        return [self._to_read(document) for document in self.documents.list_documents()]

    def get_document(self, document_id: str) -> DocumentDetail | None:
        """返回文档详情和对应 chunks."""
        document = self.documents.get_document(document_id)
        if document is None:
            return None
        chunks = [DocumentChunkRead.model_validate(chunk) for chunk in self.documents.list_chunks(document_id)]
        return DocumentDetail(**self._to_read(document).model_dump(), chunks=chunks)

    def delete_document(self, document_id: str) -> None:
        """删除文档时, 同时清理数据库记录和检索索引."""
        with self.vector_store.document_lock(document_id):
            document = self.documents.get_document(document_id)
            if document is None:
                raise DocumentNotFound("Document not found")
            chunks = self.documents.list_chunks(document_id)
            try:
                self.documents.update_parse_status(document.id, "delete_error")
            except Exception as exc:
                raise ProviderInvocationError("Document deletion failed") from exc
            try:
                self.vector_store.delete_document(document_id)
            except Exception as exc:
                self._restore_document_snapshot(
                    document.id,
                    document.filename,
                    document.parse_status,
                    chunks,
                )
                raise ProviderInvocationError("Document vector deletion failed") from exc
            try:
                self.documents.delete_document(document_id)
            except Exception as exc:
                # delete_error 已在破坏性操作前持久化, 恢复失败时仍保留明确状态和 SQLite source.
                self._restore_document_snapshot(
                    document.id,
                    document.filename,
                    document.parse_status,
                    chunks,
                )
                raise ProviderInvocationError("Document deletion failed") from exc

    def rebuild_document(self, document_id: str) -> DocumentRebuildResponse:
        """使用 SQLite 中当前 chunks 替换单个文档的向量."""
        self._require_verified_embedding()
        with self.vector_store.document_lock(document_id):
            document = self.documents.get_document(document_id)
            if document is None:
                raise DocumentNotFound("Document not found")
            chunks = self.documents.list_chunks(document_id)
            self._index_document(document.id, document.filename, chunks)
            self._mark_document_ready(document.id)
            return DocumentRebuildResponse(document_id=document.id, status="rebuilt")

    def rebuild_all(self) -> DocumentRebuildAllResponse:
        """逐文档重建向量, 单个失败不阻断其余文档."""
        self._require_verified_embedding()
        succeeded_document_ids: list[str] = []
        failed_documents: dict[str, str] = {}
        for document in self.documents.list_documents():
            try:
                with self.vector_store.document_lock(document.id):
                    current_document = self.documents.get_document(document.id)
                    if current_document is None:
                        raise DocumentNotFound("Document not found")
                    chunks = self.documents.list_chunks(document.id)
                    self._index_document(document.id, current_document.filename, chunks)
                    self._mark_document_ready(document.id)
            except Exception as exc:
                failed_documents[document.id] = (
                    exc.message
                    if isinstance(exc, ProviderInvocationError)
                    else "Document rebuild failed"
                )
            else:
                succeeded_document_ids.append(document.id)
        return DocumentRebuildAllResponse(
            succeeded_document_ids=succeeded_document_ids,
            failed_documents=failed_documents,
        )

    def _require_verified_embedding(self) -> None:
        """生产装配中必须先通过 Embedding 验证门禁."""
        self.embedding_gate.require_verified_embedding()

    def _index_document(self, document_id: str, filename: str, chunks: list[ChunkRecord]) -> None:
        """执行向量替换, 并把底层异常归一化为安全的项目错误."""
        try:
            self.vector_store.index_chunks(document_id, filename, chunks)
        except Exception as exc:
            raise ProviderInvocationError("Document indexing failed") from exc

    def _mark_document_ready(self, document_id: str) -> None:
        """成功重建后把可恢复失败态收敛回 ready, 并归一化 SQLite 异常."""
        try:
            self.documents.update_parse_status(document_id, "ready")
        except Exception as exc:
            raise ProviderInvocationError("Document rebuild failed") from exc

    def _restore_document_snapshot(
        self,
        document_id: str,
        filename: str,
        parse_status: str,
        chunks: list[ChunkRecord],
    ) -> None:
        """尽力恢复删除前向量; 只有向量恢复成功后才恢复原 parse_status."""
        try:
            self.vector_store.index_chunks(document_id, filename, chunks)
        except Exception:
            return
        with suppress(Exception):
            self.documents.update_parse_status(document_id, parse_status)

    def _format_from_filename(self, filename: str) -> str:
        """从文件名中提取扩展名, 用于白名单校验."""
        if "." not in filename:
            return ""
        return filename.rsplit(".", 1)[-1].lower()

    def _to_read(self, document) -> DocumentRead:
        """把仓储对象转换成响应模型."""
        return DocumentRead.model_validate(document)
