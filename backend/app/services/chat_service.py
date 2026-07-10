"""聊天服务, 负责检索上下文、调用模型和记录问答日志."""

from collections.abc import Iterable
from time import perf_counter

from app.core.errors import ProviderInvocationError
from app.rag.chains import build_messages
from app.rag.providers import ProviderFactory
from app.rag.streaming import to_sse_event
from app.rag.vector_store import InMemoryVectorStore, RetrievedChunk
from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.qa_logs import QALogRepository
from app.schemas.chat import ChatRequest, ChatResponse, Citation
from app.services.config_service import ConfigService


class ChatService:
    """封装普通问答和流式问答两条业务路径."""

    def __init__(
        self,
        vector_store: InMemoryVectorStore,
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
        # 检索(需传question、以及该用户的文档)
        chunks = self.vector_store.retrieve(request.question, request.document_ids)
        citations = [_citation_from_chunk(chunk) for chunk in chunks]
        self.sessions.add_message(session_id, "user", request.question)
        config = self.config_service.get_active_provider_config()
        try:
            # 即使没有检索到文档, 也交给 prompt 告诉模型当前上下文状态。
            model = self.provider_factory.create_chat_model(config)
            messages = build_messages(request.question, chunks, history)
            answer = model.invoke(messages)

            self.sessions.add_message(session_id, "assistant", answer)
            log = self.logs.create_log(
                session_id=session_id,
                question=request.question,
                answer=answer,
                citations=[citation.model_dump() for citation in citations],
                provider_type=config.provider_type,
                model=config.model,
                latency_ms=int((perf_counter() - started) * 1000),
                error=None,
            )
            return ChatResponse(
                answer=answer,
                session_id=session_id,
                citations=citations,
                log_id=log.id,
            )
        except Exception as exc:
            self.logs.create_log(
                session_id=session_id,
                question=request.question,
                answer=None,
                citations=[citation.model_dump() for citation in citations],
                provider_type=config.provider_type,
                model=config.model,
                latency_ms=int((perf_counter() - started) * 1000),
                error=str(exc),
            )
            raise ProviderInvocationError(_normalize_provider_error(exc)) from exc

    def stream(self, request: ChatRequest) -> Iterable[str]:
        """执行流式问答, 以 SSE 事件逐步输出引用和回答内容."""
        started = perf_counter()
        session_id, history = self._prepare_session(request)
        chunks = self.vector_store.retrieve(request.question, request.document_ids)
        citations = [_citation_from_chunk(chunk) for chunk in chunks]
        self.sessions.add_message(session_id, "user", request.question)
        config = self.config_service.get_active_provider_config()
        answer_parts: list[str] = []

        for citation in citations:
            yield to_sse_event("citation", citation.model_dump())

        try:
            model = self.provider_factory.create_chat_model(config)
            messages = build_messages(request.question, chunks, history)
            for chunk in model.stream(messages):
                answer_parts.append(chunk)
                yield to_sse_event("delta", {"content": chunk})

            answer = "".join(answer_parts)
            self.sessions.add_message(session_id, "assistant", answer)
            log = self.logs.create_log(
                session_id=session_id,
                question=request.question,
                answer=answer,
                citations=[citation.model_dump() for citation in citations],
                provider_type=config.provider_type,
                model=config.model,
                latency_ms=int((perf_counter() - started) * 1000),
                error=None,
            )
            yield to_sse_event("done", {"session_id": session_id, "log_id": log.id})
        except Exception as exc:
            self.logs.create_log(
                session_id=session_id,
                question=request.question,
                answer="".join(answer_parts) or None,
                citations=[citation.model_dump() for citation in citations],
                provider_type=config.provider_type,
                model=config.model,
                latency_ms=int((perf_counter() - started) * 1000),
                error=str(exc),
            )
            yield to_sse_event("error", {"message": _normalize_provider_error(exc)})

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


def _normalize_provider_error(exc: Exception) -> str:
    """把 provider 层异常转换成前端可直接展示的稳定文案."""
    message = str(exc).strip() or exc.__class__.__name__
    lowered = message.lower()

    if isinstance(exc, UnicodeEncodeError) or ("ascii" in lowered and "can't encode" in lowered):
        return (
            "当前模型网关不支持中文或其他 Unicode 文本。"
            "请切换兼容性更好的 OpenAI 兼容网关，或改用官方 OpenAI / Ollama 端点。"
        )

    return f"模型调用失败: {message}"
