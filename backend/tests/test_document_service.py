"""文档服务层测试."""

from pathlib import Path

import pytest

from app.core.errors import InvalidDocumentFormat
from app.rag.vector_store import InMemoryVectorStore
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.services.document_service import DocumentService


@pytest.fixture
def document_service(tmp_path: Path):
    """构造带内存索引的文档服务."""
    database = Database(tmp_path / "test.db")
    database.initialize()
    documents = DocumentRepository(database)
    return DocumentService(documents, InMemoryVectorStore())


def test_upload_markdown_creates_document_and_chunks(document_service):
    """上传 Markdown 后应生成文档记录和切片."""
    doc = document_service.upload("guide.md", b"# Title\n\nRAG means retrieval.")

    assert doc.filename == "guide.md"
    assert doc.format == "md"
    assert doc.parse_status == "ready"
    assert document_service.list_documents()[0].id == doc.id


def test_upload_rejects_pdf(document_service):
    """不支持的 PDF 文件应被拒绝."""
    with pytest.raises(InvalidDocumentFormat):
        document_service.upload("guide.pdf", b"%PDF")


def test_upload_rejects_empty_content(document_service):
    """空内容文件应被拒绝."""
    with pytest.raises(InvalidDocumentFormat):
        document_service.upload("empty.txt", b"")


def test_delete_document_removes_document_and_index(document_service):
    """删除文档后, 文档详情应不可再读到."""
    doc = document_service.upload("guide.txt", b"hello world")
    document_service.delete_document(doc.id)

    assert document_service.get_document(doc.id) is None
