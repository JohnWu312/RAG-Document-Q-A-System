"""问答日志接口的响应模型."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.chat import Citation


class QALogRead(BaseModel):
    """单条问答日志的对外结构."""
    id: str
    session_id: str
    question: str
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    provider_type: str | None = None
    model: str | None = None
    latency_ms: int | None = None
    created_at: datetime
    error: str | None = None

    model_config = ConfigDict(from_attributes=True)


class QALogListResponse(BaseModel):
    """问答日志列表响应包装结构."""
    items: list[QALogRead]


class QALogDetailRead(QALogRead):
    """单条日志详情, 在摘要字段之外返回完整 trace."""

    trace: dict | None = None
