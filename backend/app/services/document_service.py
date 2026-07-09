"""文档服务, 负责上传校验、解析、切分和索引同步."""

import hashlib

from app.core.errors import DocumentNotFound, InvalidDocumentFormat
from app.rag.loaders import load_document
from app.rag.splitter import split_documents
from app.rag.vector_store import InMemoryVectorStore
from app.repositories.documents import DocumentRepository
from app.schemas.documents import DocumentChunkRead, DocumentDetail, DocumentRead


class DocumentService:
    """把文档管理相关的业务流程收敛在一处."""

    supported_formats = {"txt", "md"}

    def __init__(
        self,
        documents: DocumentRepository,
        vector_store: InMemoryVectorStore,
    ) -> None:
        self.documents = documents
        self.vector_store = vector_store

    def upload(self, filename: str, content: bytes) -> DocumentRead:
        """上传文档后, 同时完成持久化、切分和内存索引."""

        # 校验文档
        document_format = self._format_from_filename(filename)
        if document_format not in self.supported_formats:
            raise InvalidDocumentFormat("Only TXT and Markdown documents are supported")
        if not content.strip():
            raise InvalidDocumentFormat("Document content must not be empty")

        # 先保存文档元数据, 再把文本切成 chunks 写库并建立索引.
        content_hash = hashlib.sha256(content).hexdigest()
        document = self.documents.create_document(
            filename=filename,
            format=document_format,
            size_bytes=len(content),
            content_hash=content_hash,
            parse_status="ready",
        )
        loaded = load_document(filename, content)
        split = split_documents(loaded)
        chunk_records = self.documents.add_chunks(
            document.id,
            [chunk.page_content for chunk in split if chunk.page_content.strip()],
        )
        # 向量数据库
        self.vector_store.index_chunks(document.id, filename, chunk_records)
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
        if self.documents.get_document(document_id) is None:
            raise DocumentNotFound("Document not found")
        self.documents.delete_document(document_id)
        self.vector_store.delete_document(document_id)

    def _format_from_filename(self, filename: str) -> str:
        """从文件名中提取扩展名, 用于白名单校验."""
        if "." not in filename:
            return ""
        return filename.rsplit(".", 1)[-1].lower()

    def _to_read(self, document) -> DocumentRead:
        """把仓储对象转换成响应模型."""
        return DocumentRead.model_validate(document)
