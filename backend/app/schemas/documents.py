"""文档管理接口的响应模型."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentRead(BaseModel):
    """文档列表中的基础信息."""
    id: str
    filename: str
    format: str
    size_bytes: int
    parse_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentChunkRead(BaseModel):
    """文档详情里的单个文本切片."""
    id: str
    document_id: str
    chunk_index: int
    content: str

    model_config = ConfigDict(from_attributes=True)


class DocumentDetail(DocumentRead):
    """文档详情, 在基础信息上额外附带 chunks."""
    chunks: list[DocumentChunkRead] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    """文档列表响应包装结构."""
    items: list[DocumentRead]


class DocumentRebuildResponse(BaseModel):
    """单文档重建结果."""
    document_id: str
    status: str


class DocumentRebuildAllResponse(BaseModel):
    """全量文档重建结果, 分别记录成功和失败文档."""
    succeeded_document_ids: list[str] = Field(default_factory=list)
    failed_documents: dict[str, str] = Field(default_factory=dict)
