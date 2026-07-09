"""聊天接口的请求和响应模型."""

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """回答里引用到的文档片段信息."""

    document_id: str
    filename: str
    chunk_id: str
    snippet: str
    score: float | None = None


class ChatRequest(BaseModel):
    """聊天请求, 支持指定会话和限定文档范围."""

    question: str = Field(min_length=1)
    session_id: str | None = None
    document_ids: list[str] | None = None


class ChatResponse(BaseModel):
    """聊天响应, 返回答案、会话 ID 和引用列表."""

    answer: str
    session_id: str
    citations: list[Citation] = Field(default_factory=list)
    log_id: str | None = None
