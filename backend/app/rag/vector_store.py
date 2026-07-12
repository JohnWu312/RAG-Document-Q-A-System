"""基于 Chroma 的向量存储适配层."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock, RLock
from uuid import uuid4

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.repositories.documents import ChunkRecord


@dataclass(frozen=True)
class RetrievedChunk:
    """返回给上层服务的检索结果对象."""

    chunk_id: str
    document_id: str
    filename: str
    content: str
    score: float


class ChromaVectorStore:
    """将 LangChain Chroma 隔离在项目内部检索接口之后."""

    collection_name = "document_chunks"

    def __init__(
        self,
        persist_directory: Path,
        embeddings_provider: Callable[[], Embeddings | None],
    ) -> None:
        self.persist_directory = persist_directory
        self.embeddings_provider = embeddings_provider
        self._document_locks: dict[str, RLock] = {}
        self._document_locks_guard = Lock()

    @contextmanager
    def document_lock(self, document_id: str) -> Iterator[None]:
        """串行化同一文档的向量和 SQLite 生命周期, 不阻塞其他文档."""
        with self._document_locks_guard:
            lock = self._document_locks.setdefault(document_id, RLock())
        with lock:
            yield

    def index_chunks(self, document_id: str, filename: str, chunks: list[ChunkRecord]) -> None:
        """先写完整新版本, 成功后再删除旧版本, 避免重建失败丢失索引."""
        with self.document_lock(document_id):
            self._index_chunks_locked(document_id, filename, chunks)

    def _index_chunks_locked(
        self,
        document_id: str,
        filename: str,
        chunks: list[ChunkRecord],
    ) -> None:
        store = self._get_store()
        if store is None:
            raise RuntimeError("Embedding client is required for vector indexing")
        old_ids = list(store.get(where={"document_id": document_id}, include=[])["ids"])
        documents = [
            Document(
                page_content=chunk.content,
                metadata={
                    "chunk_id": chunk.id,
                    "document_id": document_id,
                    "filename": filename,
                    "chunk_index": chunk.chunk_index,
                },
            )
            for chunk in chunks
        ]
        if not documents:
            if old_ids:
                store.delete(ids=old_ids)
            return

        # vector ID 每次写入都唯一, SQLite chunk ID 继续保存在 metadata 中供业务层返回.
        new_ids = [str(uuid4()) for _chunk in chunks]
        try:
            store.add_documents(documents, ids=new_ids)
        except Exception:
            store.delete(ids=new_ids)
            raise

        try:
            if old_ids:
                store.delete(ids=old_ids)
        except Exception:
            # 旧版本删除失败时撤回新版本, 让调用方重试后仍从完整旧索引开始.
            store.delete(ids=new_ids)
            raise

    def delete_document(self, document_id: str) -> None:
        """按文档 ID 删除 Chroma 中对应的全部记录."""
        with self.document_lock(document_id):
            self._get_store(embeddings_required=False).delete(where={"document_id": document_id})

    def retrieve(
        self,
        question: str,
        document_ids: list[str] | None = None,
        limit: int = 4,
    ) -> list[RetrievedChunk]:
        """检索相关切片, 并在有范围限制时使用 Chroma 元数据过滤."""

        if document_ids == []:
            return []
        store = self._get_store()
        if store is None:
            return []
        metadata_filter = {"document_id": {"$in": document_ids}} if document_ids is not None else None
        # 检索-附带相似度分数
        results = store.similarity_search_with_relevance_scores(
            question,
            k=limit,
            filter=metadata_filter,
        )
        return [
            RetrievedChunk(
                chunk_id=document.metadata["chunk_id"],
                document_id=document.metadata["document_id"],
                filename=document.metadata["filename"],
                content=document.page_content,
                score=float(score),
            )
            for document, score in results
        ]

    def _get_store(self, embeddings_required: bool = True) -> Chroma | None:
        """仅在向量操作前取得当前已验证的 Embedding 客户端."""
        embeddings = self.embeddings_provider() if embeddings_required else None
        if embeddings_required and embeddings is None:
            return None
        return Chroma(
            collection_name=self.collection_name,
            persist_directory=str(self.persist_directory),
            embedding_function=embeddings,
        )
