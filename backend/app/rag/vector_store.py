"""内存检索实现, 用于当前版本的轻量 RAG 流程."""

import re
from dataclasses import dataclass

from app.repositories.documents import ChunkRecord


@dataclass(frozen=True)
class RetrievedChunk:
    """返回给上层服务的检索结果对象."""

    chunk_id: str
    document_id: str
    filename: str
    content: str
    score: float


class InMemoryVectorStore:
    """用简单分词重叠分数实现的内存检索器."""

    def __init__(self) -> None:
        self._chunks: list[RetrievedChunk] = []

    def index_chunks(self, document_id: str, filename: str, chunks: list[ChunkRecord]) -> None:
        """重新写入某个文档的全部 chunks, 保证索引和数据库一致."""

        self.delete_document(document_id)
        for chunk in chunks:
            self._chunks.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=document_id,
                    filename=filename,
                    content=chunk.content,
                    score=0.0,
                )
            )

    def delete_document(self, document_id: str) -> None:
        """删除某个文档在内存中的所有索引项（过滤）"""
        self._chunks = [chunk for chunk in self._chunks if chunk.document_id != document_id]

    def retrieve(
        self,
        question: str,
        document_ids: list[str] | None = None,
        limit: int = 4,
    ) -> list[RetrievedChunk]:
        """按分词重叠度做简单召回和排序."""

        query_tokens = set(_tokens(question))
        candidates = [chunk for chunk in self._chunks if document_ids is None or chunk.document_id in document_ids]
        scored = []
        for chunk in candidates:
            chunk_tokens = set(_tokens(chunk.content))
            score = len(query_tokens & chunk_tokens) / max(len(query_tokens), 1)
            if score > 0:
                scored.append(
                    RetrievedChunk(
                        chunk_id=chunk.chunk_id,
                        document_id=chunk.document_id,
                        filename=chunk.filename,
                        content=chunk.content,
                        score=score,
                    )
                )
        return sorted(scored, key=lambda chunk: chunk.score, reverse=True)[:limit]


def _tokens(text: str) -> list[str]:
    """提取参与简单相似度计算的 token."""

    # 提取字符串
    return re.findall(r"\w+", text.lower())
