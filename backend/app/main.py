"""FastAPI 应用入口, 负责装配仓储、服务和路由."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import chat, config, documents, logs
from app.core.errors import ApiError
from app.rag.providers import ProviderFactory
from app.rag.vector_store import InMemoryVectorStore
from app.repositories.chat_sessions import ChatSessionRepository
from app.repositories.database import Database
from app.repositories.documents import DocumentRepository
from app.repositories.provider_config import ProviderConfigRepository
from app.repositories.qa_logs import QALogRepository
from app.services.chat_service import ChatService
from app.services.config_service import ConfigService
from app.services.document_service import DocumentService


def create_app(data_dir: Path | None = None) -> FastAPI:
    """创建应用实例, 方便生产环境和测试环境复用同一套装配逻辑."""

    app = FastAPI(title="Document Q&A Backend")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 数据库文件
    root_data_dir = Path(data_dir) if data_dir is not None else Path(".data")
    database = Database(root_data_dir / "app.db")
    database.initialize()
    vector_store = InMemoryVectorStore()

    # 基础设施和服务挂到 app.state, 路由层只做转发
    app.state.database = database
    app.state.vector_store = vector_store
    app.state.document_repository = DocumentRepository(database)
    app.state.provider_config_repository = ProviderConfigRepository(database)
    app.state.chat_session_repository = ChatSessionRepository(database)
    app.state.qa_log_repository = QALogRepository(database)
    app.state.document_service = DocumentService(
        app.state.document_repository,
        vector_store,
    )
    app.state.config_service = ConfigService(app.state.provider_config_repository)
    app.state.chat_service = ChatService(
        vector_store=vector_store,
        sessions=app.state.chat_session_repository,
        logs=app.state.qa_log_repository,
        config_service=app.state.config_service,
        provider_factory=ProviderFactory(),
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        """提供最小健康检查, 便于启动后快速确认服务可用."""
        return {"status": "ok"}

    @app.exception_handler(ApiError)
    def api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
        """把业务异常统一转成稳定的 JSON 错误响应."""
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "details": exc.details},
        )

    # 路由拆分
    app.include_router(documents.router)
    app.include_router(config.router)
    app.include_router(chat.router)
    app.include_router(logs.router)

    return app
