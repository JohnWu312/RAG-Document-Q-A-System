"""聊天接口, 对外暴露普通问答和流式问答能力."""

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _service(request: Request):
    """从 FastAPI 请求上下文里取出已经装配好的聊天服务."""
    return request.app.state.chat_service


@router.post("", response_model=ChatResponse)
def ask(request: Request, chat_request: ChatRequest) -> ChatResponse:
    """普通问答接口, 一次性返回完整回答和引用信息."""
    return _service(request).ask(chat_request)


@router.post("/stream")
def stream(request: Request, chat_request: ChatRequest) -> StreamingResponse:
    """流式问答接口, 通过 SSE 持续返回增量内容."""
    return StreamingResponse(
        _service(request).stream(chat_request),
        media_type="text/event-stream",
    )
