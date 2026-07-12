"""问答日志接口, 用于查看历史问答结果."""

from fastapi import APIRouter, Request

from app.core.errors import QALogNotFound
from app.schemas.chat import Citation
from app.schemas.logs import QALogDetailRead, QALogListResponse, QALogRead

router = APIRouter(prefix="/api/logs", tags=["logs"])


@router.get("/qa", response_model=QALogListResponse)
def list_qa_logs(request: Request) -> QALogListResponse:
    """把仓储层日志记录转换成对外稳定的响应结构."""
    logs = [_summary_response(record) for record in request.app.state.qa_log_repository.list_logs()]
    return QALogListResponse(items=logs)


@router.get("/qa/{log_id}", response_model=QALogDetailRead)
def get_qa_log(request: Request, log_id: str) -> QALogDetailRead:
    """返回指定日志的完整 trace, 便于审计模型实际输入输出."""
    record = request.app.state.qa_log_repository.get_log(log_id)
    if record is None:
        raise QALogNotFound("Q&A log not found")
    return QALogDetailRead(**_summary_response(record).model_dump(), trace=record.trace)


def _summary_response(record) -> QALogRead:
    """把仓储记录映射成不包含 trace 的摘要响应."""
    return QALogRead(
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
