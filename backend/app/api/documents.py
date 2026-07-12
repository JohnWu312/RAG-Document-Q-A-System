"""文档管理接口, 负责上传、列表、详情和删除."""

from fastapi import APIRouter, Request, UploadFile

from app.core.errors import DocumentNotFound
from app.schemas.documents import (
    DocumentDetail,
    DocumentListResponse,
    DocumentRead,
    DocumentRebuildAllResponse,
    DocumentRebuildResponse,
)

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _service(request: Request):
    """统一从请求上下文获取文档服务."""
    return request.app.state.document_service


@router.post("", response_model=DocumentRead)
async def upload_document(request: Request, file: UploadFile) -> DocumentRead:
    """上传单个文档并触发解析、切分和索引."""
    content = await file.read()
    return _service(request).upload(file.filename or "document", content)


@router.post("/initialize-defaults", response_model=DocumentListResponse)
def initialize_default_documents(request: Request) -> DocumentListResponse:
    """读取仓库内置示例文档并建立当前 Embedding 的向量索引."""
    return DocumentListResponse(items=_service(request).initialize_default_documents())


@router.get("", response_model=DocumentListResponse)
def list_documents(request: Request) -> DocumentListResponse:
    """返回当前未删除的文档列表."""
    return DocumentListResponse(items=_service(request).list_documents())


@router.post("/rebuild", response_model=DocumentRebuildAllResponse)
def rebuild_all_documents(request: Request) -> DocumentRebuildAllResponse:
    """使用 SQLite chunks 逐文档重建全部向量."""
    return _service(request).rebuild_all()


@router.post("/{document_id}/rebuild", response_model=DocumentRebuildResponse)
def rebuild_document(request: Request, document_id: str) -> DocumentRebuildResponse:
    """使用 SQLite chunks 重建指定文档向量."""
    return _service(request).rebuild_document(document_id)


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(request: Request, document_id: str) -> DocumentDetail:
    """返回文档详情, 包括切分后的 chunks."""
    document = _service(request).get_document(document_id)
    if document is None:
        raise DocumentNotFound("Document not found")
    return document


@router.delete("/{document_id}")
def delete_document(request: Request, document_id: str) -> dict[str, str]:
    """删除文档, 同时清理持久化记录和内存索引."""
    _service(request).delete_document(document_id)
    return {"status": "deleted"}
