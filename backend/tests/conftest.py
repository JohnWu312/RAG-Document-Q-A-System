"""测试公共初始化, 确保 pytest 能正确导入 app 包."""

import sys
from collections.abc import Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock, RLock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    # 把 backend 目录加入导入路径, 这样测试里可以直接 import app.*.
    sys.path.insert(0, str(PROJECT_ROOT))

@dataclass(frozen=True)
class FakeRetrievedChunk:
    chunk_id: str
    document_id: str
    filename: str
    content: str
    score: float


class FakeVectorStore:
    """提供服务层测试所需的最小向量存储接口."""

    def __init__(self) -> None:
        self.chunks: list[FakeRetrievedChunk] = []
        self._document_locks: dict[str, RLock] = {}
        self._document_locks_guard = Lock()

    @contextmanager
    def document_lock(self, document_id: str):
        with self._document_locks_guard:
            lock = self._document_locks.setdefault(document_id, RLock())
        with lock:
            yield

    def index_chunks(self, document_id: str, filename: str, chunks: list) -> None:
        with self.document_lock(document_id):
            self.delete_document(document_id)
            self.chunks.extend(
                FakeRetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=document_id,
                    filename=filename,
                    content=chunk.content,
                    score=1.0,
                )
                for chunk in chunks
            )

    def delete_document(self, document_id: str) -> None:
        with self.document_lock(document_id):
            self.chunks = [chunk for chunk in self.chunks if chunk.document_id != document_id]

    def retrieve(
        self,
        _question: str,
        document_ids: list[str] | None = None,
        _limit: int = 4,
    ) -> list[FakeRetrievedChunk]:
        return [chunk for chunk in self.chunks if document_ids is None or chunk.document_id in document_ids]


class FakeEmbeddingGate:
    """提供文档写入测试所需的最小 Embedding 验证门禁."""

    def __init__(self, verified: bool = True) -> None:
        self.verified = verified
        self.calls = 0

    def require_verified_embedding(self) -> None:
        """记录验证调用, 并在未验证时返回项目业务错误."""
        self.calls += 1
        if not self.verified:
            from app.core.errors import InvalidEmbeddingConfig

            raise InvalidEmbeddingConfig("A verified embedding configuration is required")


class DeterministicChatModel:
    """提供不访问外部服务的确定性聊天模型."""

    def invoke(self, messages: list[dict[str, str]]) -> str:
        question = next(
            message["content"] for message in reversed(messages) if message["role"] == "user"
        )
        if any("RAG" in message["content"] for message in messages):
            return f"Test answer about RAG for: {question}"
        return f"Test answer for: {question}"

    def stream(self, messages: list[dict[str, str]]) -> Iterable[str]:
        for word in self.invoke(messages).split():
            yield word + " "


class FakeProviderFactory:
    """在测试中隔离外部 provider 客户端创建."""

    def __init__(self, model=None) -> None:
        self.model = model or DeterministicChatModel()

    def create_chat_model(self, _config):
        return self.model


def configure_test_chat(app, model=None):
    """为 API 测试显式保存 provider 配置并注入确定性模型."""
    from app.services.document_service import DocumentService

    vector_store = FakeVectorStore()
    app.state.vector_store = vector_store
    app.state.document_service = DocumentService(
        app.state.document_repository,
        vector_store,
        FakeEmbeddingGate(),
    )
    app.state.chat_service.vector_store = vector_store
    app.state.provider_config_repository.save_active("local", "test-chat", None, {})
    app.state.chat_service.provider_factory = FakeProviderFactory(model)
    return app
