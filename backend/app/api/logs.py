"""问答日志接口, 用于查看历史问答结果."""

from fastapi import APIRouter, Request

from app.schemas.chat import Citation
from app.schemas.logs import QALogListResponse, QALogRead

router = APIRouter(prefix="/api/logs", tags=["logs"])


@router.get("/qa", response_model=QALogListResponse)
def list_qa_logs(request: Request) -> QALogListResponse:
    """把仓储层日志记录转换成对外稳定的响应结构."""
    logs = []
    for record in request.app.state.qa_log_repository.list_logs():
        logs.append(
            QALogRead(
                id=record.id,
                session_id=record.session_id,
                question=record.question,
                answer=record.answer,
                citations=[Citation(**citation) for citation in record.citations],
                provider_type=record.provider_type,
                model=record.model,
                latency_ms=record.latency_ms,
                created_at=record.created_at,
                error=record.error,
            )
        )
    return QALogListResponse(items=logs)
