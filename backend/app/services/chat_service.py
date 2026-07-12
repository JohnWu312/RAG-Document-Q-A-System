"""聊天服务, 负责检索上下文、调用模型和记录问答日志."""

from collections.abc import Iterable
from time import perf_counter

from app.core.errors import ApiError, ProviderInvocationError
from app.rag.chains import build_messages
from app.rag.providers import ProviderFactory
from app.rag.streaming import to_sse_event
from app.rag.vector_store import ChromaVectorStore, RetrievedChunk
from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.qa_logs import QALogRepository
from app.schemas.chat import ChatRequest, ChatResponse, Citation
from app.services.config_service import ConfigService


class ChatService:
    """封装普通问答和流式问答两条业务路径."""

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        sessions: ChatSessionRepository,
        logs: QALogRepository,
        config_service: ConfigService,
        provider_factory: ProviderFactory,
        max_history_messages: int = 8,
    ) -> None:
        self.vector_store = vector_store
        self.sessions = sessions
        self.logs = logs
        self.config_service = config_service
        self.provider_factory = provider_factory
        self.max_history_messages = max_history_messages

    def ask(self, request: ChatRequest) -> ChatResponse:
        """执行一次完整问答, 返回最终答案和引用信息."""
        started = perf_counter()
        session_id, history = self._prepare_session(request)
        chunks: list[RetrievedChunk] = []
        citations: list[Citation] = []
        messages: list[dict[str, str]] = []
        provider_type: str | None = None
        model_name: str | None = None
        api_key: str | None = None
        stage = "config"
        try:
            config = self.config_service.get_active_provider_config()
            provider_type = config.provider_type
            model_name = config.model
            api_key = config.api_key
            stage = "retrieval"
            chunks = self.vector_store.retrieve(request.question, request.document_ids)
            citations = [_citation_from_chunk(chunk) for chunk in chunks]
            stage = "messages"
            messages = build_messages(request.question, chunks, history)
            self.sessions.add_message(session_id, "user", request.question)
            stage = "provider"
            # 即使没有检索到文档, 也交给 prompt 告诉模型当前上下文状态.
            model = self.provider_factory.create_chat_model(config)
            answer = model.invoke(messages)
            self.sessions.add_message(session_id, "assistant", answer)
        except Exception as exc:
            safe_exception = _safe_chat_error(exc, stage, api_key)
            self._persist_log(
                started=started,
                session_id=session_id,
                question=request.question,
                citations=citations,
                chunks=chunks,
                messages=messages,
                provider_type=provider_type,
                model=model_name,
                model_output=None,
                error=safe_exception.message,
            )
            raise safe_exception from None

        log = self._persist_log(
            started=started,
            session_id=session_id,
            question=request.question,
            citations=citations,
            chunks=chunks,
            messages=messages,
            provider_type=provider_type,
            model=model_name,
            model_output=answer,
            error=None,
        )
        return ChatResponse(
            answer=answer,
            session_id=session_id,
            citations=citations,
            log_id=log.id,
        )

    def stream(self, request: ChatRequest) -> Iterable[str]:
        """执行流式问答, 以 SSE 事件逐步输出引用和回答内容."""
        started = perf_counter()
        session_id, history = self._prepare_session(request)
        chunks: list[RetrievedChunk] = []
        citations: list[Citation] = []
        messages: list[dict[str, str]] = []
        answer_parts: list[str] = []
        provider_type: str | None = None
        model_name: str | None = None
        api_key: str | None = None
        stage = "config"

        try:
            config = self.config_service.get_active_provider_config()
            provider_type = config.provider_type
            model_name = config.model
            api_key = config.api_key
            stage = "retrieval"
            # 检索
            chunks = self.vector_store.retrieve(request.question, request.document_ids)
            citations = [_citation_from_chunk(chunk) for chunk in chunks]
            stage = "messages"
            messages = build_messages(request.question, chunks, history)
            self.sessions.add_message(session_id, "user", request.question)
            for citation in citations:
                yield to_sse_event("citation", citation.model_dump())
            stage = "provider"
            model = self.provider_factory.create_chat_model(config)
            for chunk in model.stream(messages):
                answer_parts.append(chunk)
                yield to_sse_event("delta", {"content": chunk})

            answer = "".join(answer_parts)
            self.sessions.add_message(session_id, "assistant", answer)
            log = self._persist_log(
                started=started,
                session_id=session_id,
                question=request.question,
                citations=citations,
                chunks=chunks,
                messages=messages,
                provider_type=provider_type,
                model=model_name,
                model_output=answer,
                error=None,
            )
            yield to_sse_event("done", {"session_id": session_id, "log_id": log.id})
        except Exception as exc:
            safe_exception = _safe_chat_error(exc, stage, api_key)
            log = self._persist_log(
                started=started,
                session_id=session_id,
                question=request.question,
                citations=citations,
                chunks=chunks,
                messages=messages,
                provider_type=provider_type,
                model=model_name,
                model_output="".join(answer_parts) or None,
                error=safe_exception.message,
            )
            yield to_sse_event(
                "error",
                {"message": safe_exception.message, "log_id": log.id},
            )

    def _persist_log(
        self,
        *,
        started: float,
        session_id: str,
        question: str,
        citations: list[Citation],
        chunks: list[RetrievedChunk],
        messages: list[dict[str, str]],
        provider_type: str | None,
        model: str | None,
        model_output: str | None,
        error: str | None,
    ):
        """统一保存普通与 SSE 路径的日志摘要和完整 trace."""
        latency_ms = int((perf_counter() - started) * 1000)
        trace = _build_trace(
            retrieval_query=question,
            chunks=chunks,
            messages=messages,
            model_output=model_output,
            provider_type=provider_type,
            model=model,
            latency_ms=latency_ms,
            error=error,
        )
        return self.logs.create_log(
            session_id=session_id,
            question=question,
            answer=model_output,
            citations=[citation.model_dump() for citation in citations],
            provider_type=provider_type,
            model=model,
            latency_ms=latency_ms,
            error=error,
            trace=trace,
        )

    def _prepare_session(self, request: ChatRequest):
        """复用已有会话或创建新会话, 并取回最近的上下文消息."""
        if request.session_id and self.sessions.get_session(request.session_id):
            session_id = request.session_id
        else:
            session_id = self.sessions.create_session().id
        history = self.sessions.recent_messages(session_id, self.max_history_messages)
        return session_id, history


def _citation_from_chunk(chunk: RetrievedChunk) -> Citation:
    """把检索结果转换成对外响应里的 citation 结构."""
    return Citation(
        document_id=chunk.document_id,
        filename=chunk.filename,
        chunk_id=chunk.chunk_id,
        snippet=chunk.content[:200],
        score=chunk.score,
    )


def _build_trace(
    *,
    retrieval_query: str,
    chunks: list[RetrievedChunk],
    messages: list[dict[str, str]],
    model_output: str | None,
    provider_type: str | None,
    model: str | None,
    latency_ms: int,
    error: str | None,
) -> dict:
    """构造只包含可审计业务数据且不接收 active config 的 trace."""
    return {
        "retrieval_query": retrieval_query,
        "retrieved_chunks": [
            {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "content": chunk.content,
                "score": chunk.score,
            }
            for chunk in chunks
        ],
        "messages": messages,
        "model_output": model_output,
        "provider": {"type": provider_type, "model": model},
        "latency_ms": latency_ms,
        "error": error,
    }


def _safe_chat_error(exc: Exception, stage: str, api_key: str | None) -> ApiError:
    """按失败阶段生成可持久化、可返回且不含底层详情的项目错误."""
    if isinstance(exc, ApiError):
        return exc.__class__(
            _redact_api_key(exc.message, api_key),
            details=_redact_sensitive_value(exc.details, api_key),
        )
    if stage == "config":
        return ProviderInvocationError("Chat configuration unavailable")
    if stage == "retrieval":
        return ProviderInvocationError("Document retrieval failed")
    if stage == "messages":
        return ProviderInvocationError("Chat message construction failed")
    return ProviderInvocationError(_normalize_provider_error(exc))


def _normalize_provider_error(exc: Exception) -> str:
    """把 provider 层异常转换成前端可直接展示的稳定文案."""
    lowered = str(exc).lower()

    if isinstance(exc, UnicodeEncodeError) or ("ascii" in lowered and "can't encode" in lowered):
        return (
            "当前模型网关不支持中文或其他 Unicode 文本."
            "请切换兼容性更好的 OpenAI 兼容网关, 或改用官方 OpenAI / Ollama 端点."
        )

    return "模型调用失败"


def _redact_api_key(message: str, api_key: str | None) -> str:
    """从可持久化或对外错误文本中移除当前聊天 API Key."""
    if not api_key:
        return message
    return message.replace(api_key, "[REDACTED]")


def _redact_sensitive_value(value, api_key: str | None):
    """递归移除项目错误 details 中可能出现的当前 API Key."""
    if isinstance(value, str):
        return _redact_api_key(value, api_key)
    if isinstance(value, dict):
        return {key: _redact_sensitive_value(item, api_key) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact_sensitive_value(item, api_key) for item in value]
    return value
