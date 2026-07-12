"""Chroma 向量存储的行为测试."""

from datetime import UTC, datetime
from threading import Event, Lock, Thread

import pytest
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.rag.vector_store import ChromaVectorStore
from app.repositories.documents import ChunkRecord


class DeterministicEmbeddings(Embeddings):
    """用固定词表生成可预测向量, 避免测试依赖外部 Embedding 服务."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        lowered = text.lower()
        return [float("alpha" in lowered), float("beta" in lowered)]


def _chunk(chunk_id: str, document_id: str, chunk_index: int, content: str) -> ChunkRecord:
    return ChunkRecord(
        id=chunk_id,
        document_id=document_id,
        chunk_index=chunk_index,
        content=content,
        metadata_json="{}",
        created_at=datetime.now(UTC),
    )


def test_retrieve_filters_chroma_results_by_document_id(tmp_path):
    """Chroma 检索在指定文档范围内返回带相关性分数的切片."""
    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        embeddings_provider=DeterministicEmbeddings,
    )
    store.index_chunks("doc-a", "a.md", [_chunk("chunk-a", "doc-a", 0, "alpha reference")])
    store.index_chunks("doc-b", "b.md", [_chunk("chunk-b", "doc-b", 0, "beta reference")])

    results = store.retrieve("alpha question", document_ids=["doc-a"])

    assert [result.document_id for result in results] == ["doc-a"]
    assert results[0].chunk_id == "chunk-a"
    assert results[0].score is not None


def test_retrieve_returns_empty_without_opening_store_for_empty_document_ids(tmp_path):
    """空文档范围直接返回空结果, 不初始化底层 Chroma 存储."""

    def fail_if_embeddings_are_requested() -> Embeddings:
        raise AssertionError("empty document_ids must not open the vector store")

    store = ChromaVectorStore(
        persist_directory=tmp_path / "chroma",
        embeddings_provider=fail_if_embeddings_are_requested,
    )

    assert store.retrieve("alpha question", document_ids=[]) == []


def test_delete_document_removes_records_without_an_embedding_client(tmp_path):
    """删除只依赖 Chroma 元数据, 因此不需要当前 Embedding 密钥."""
    persist_directory = tmp_path / "chroma"
    indexed_store = ChromaVectorStore(persist_directory, DeterministicEmbeddings)
    indexed_store.index_chunks("doc-a", "a.md", [_chunk("chunk-a", "doc-a", 0, "alpha reference")])

    ChromaVectorStore(persist_directory, lambda: None).delete_document("doc-a")

    assert ChromaVectorStore(persist_directory, DeterministicEmbeddings).retrieve("alpha question") == []


def test_index_chunks_fails_explicitly_without_an_embedding_client(tmp_path):
    """补偿重建缺少 Embedding 客户端时必须显式失败, 不能把 no-op 当成恢复成功."""
    store = ChromaVectorStore(tmp_path / "chroma", lambda: None)

    with pytest.raises(RuntimeError, match="Embedding client is required"):
        store.index_chunks("doc-a", "a.md", [_chunk("chunk-a", "doc-a", 0, "alpha")])


def test_failed_rebuild_preserves_old_vectors_and_cleans_staged_ids(tmp_path, monkeypatch):
    """重建写入失败时应保留旧版本, 并清理本阶段产生的新 vector IDs."""
    persist_directory = tmp_path / "chroma"
    store = ChromaVectorStore(persist_directory, DeterministicEmbeddings)
    store.index_chunks(
        "doc-a",
        "a.md",
        [_chunk("sqlite-old", "doc-a", 0, "alpha old reference")],
    )
    inspector = Chroma(
        collection_name=store.collection_name,
        persist_directory=str(persist_directory),
        embedding_function=DeterministicEmbeddings(),
    )
    old_ids = set(inspector.get(where={"document_id": "doc-a"}, include=[])["ids"])
    staged_ids: list[str] = []
    original_add_documents = Chroma.add_documents

    def add_then_fail(self, documents, **kwargs):
        ids = list(kwargs["ids"])
        staged_ids.extend(ids)
        original_add_documents(self, documents, **kwargs)
        raise RuntimeError("chroma add failed after staging")

    monkeypatch.setattr(Chroma, "add_documents", add_then_fail)

    with pytest.raises(RuntimeError, match="after staging"):
        store.index_chunks(
            "doc-a",
            "a.md",
            [_chunk("sqlite-new", "doc-a", 0, "beta replacement")],
        )

    remaining = inspector.get(where={"document_id": "doc-a"}, include=["metadatas"])
    results = store.retrieve("alpha question", document_ids=["doc-a"])
    assert set(remaining["ids"]) == old_ids
    assert set(staged_ids).isdisjoint(remaining["ids"])
    assert [result.chunk_id for result in results] == ["sqlite-old"]
    assert [result.content for result in results] == ["alpha old reference"]


def test_successful_rebuild_removes_old_ids_and_keeps_sqlite_chunk_ids_in_metadata(tmp_path):
    """成功替换后只保留新 vector IDs, metadata.chunk_id 仍稳定指向 SQLite chunk ID."""
    persist_directory = tmp_path / "chroma"
    store = ChromaVectorStore(persist_directory, DeterministicEmbeddings)
    store.index_chunks(
        "doc-a",
        "a.md",
        [
            _chunk("sqlite-old-0", "doc-a", 0, "alpha old reference"),
            _chunk("sqlite-old-1", "doc-a", 1, "alpha old appendix"),
        ],
    )
    inspector = Chroma(
        collection_name=store.collection_name,
        persist_directory=str(persist_directory),
        embedding_function=DeterministicEmbeddings(),
    )
    old_ids = set(inspector.get(where={"document_id": "doc-a"}, include=[])["ids"])

    store.index_chunks(
        "doc-a",
        "a.md",
        [
            _chunk("sqlite-new-0", "doc-a", 0, "beta replacement"),
            _chunk("sqlite-new-1", "doc-a", 1, "beta appendix"),
        ],
    )

    remaining = inspector.get(where={"document_id": "doc-a"}, include=["metadatas"])
    remaining_ids = set(remaining["ids"])
    assert len(remaining_ids) == 2
    assert remaining_ids.isdisjoint(old_ids)
    assert {metadata["chunk_id"] for metadata in remaining["metadatas"]} == {
        "sqlite-new-0",
        "sqlite-new-1",
    }


def test_concurrent_rebuilds_for_one_document_are_serialized(monkeypatch, tmp_path):
    """同一 document_id 的两个替换不能同时读取旧版本并留下两套新向量."""

    class CoordinatedStore:
        def __init__(self) -> None:
            old = Document(
                page_content="old",
                metadata={"chunk_id": "sqlite-old", "document_id": "doc-a"},
            )
            self.records = {"vector-old": old}
            self.state_guard = Lock()
            self.first_snapshot = Event()
            self.allow_first_to_continue = Event()
            self.second_snapshot = Event()
            self.active_replacements = 0
            self.max_active_replacements = 0

        def get(self, *, where, include):
            del include
            with self.state_guard:
                ids = [
                    vector_id
                    for vector_id, document in self.records.items()
                    if document.metadata["document_id"] == where["document_id"]
                ]
                self.active_replacements += 1
                self.max_active_replacements = max(
                    self.max_active_replacements,
                    self.active_replacements,
                )
                is_first = not self.first_snapshot.is_set()
                if is_first:
                    self.first_snapshot.set()
                else:
                    self.second_snapshot.set()
            if is_first:
                assert self.allow_first_to_continue.wait(5)
            return {"ids": ids}

        def add_documents(self, documents, *, ids):
            with self.state_guard:
                self.records.update(zip(ids, documents, strict=True))

        def delete(self, *, ids=None, where=None):
            del where
            with self.state_guard:
                for vector_id in ids or []:
                    self.records.pop(vector_id, None)
                self.active_replacements -= 1

    coordinated = CoordinatedStore()
    vector_store = ChromaVectorStore(tmp_path / "chroma", DeterministicEmbeddings)
    monkeypatch.setattr(vector_store, "_get_store", lambda embeddings_required=True: coordinated)
    failures: list[BaseException] = []
    second_attempting = Event()

    def replace(chunk_id: str, content: str) -> None:
        try:
            if chunk_id == "sqlite-second":
                second_attempting.set()
            vector_store.index_chunks("doc-a", "a.md", [_chunk(chunk_id, "doc-a", 0, content)])
        except BaseException as exc:
            failures.append(exc)

    first = Thread(target=replace, args=("sqlite-first", "alpha first"))
    second = Thread(target=replace, args=("sqlite-second", "beta second"))
    first.start()
    assert coordinated.first_snapshot.wait(5)
    second.start()
    assert second_attempting.wait(5)
    second_entered_before_release = coordinated.second_snapshot.wait(1)
    coordinated.allow_first_to_continue.set()
    first.join(5)
    second.join(5)

    assert not first.is_alive()
    assert not second.is_alive()
    assert failures == []
    assert not second_entered_before_release
    assert coordinated.max_active_replacements == 1
    assert len(coordinated.records) == 1
    assert {document.metadata["chunk_id"] for document in coordinated.records.values()} == {
        "sqlite-second"
    }


def test_rebuilds_for_different_documents_can_run_in_parallel(monkeypatch, tmp_path):
    """每文档锁不能退化为全局锁, 不同 document_id 仍可同时进入替换流程."""

    class ParallelStore:
        def __init__(self) -> None:
            self.first_entered = Event()
            self.release_first = Event()
            self.second_entered = Event()

        def get(self, *, where, include):
            del include
            if where["document_id"] == "doc-a":
                self.first_entered.set()
                assert self.release_first.wait(5)
            else:
                self.second_entered.set()
            return {"ids": []}

        def add_documents(self, documents, *, ids):
            del documents, ids

        def delete(self, *, ids=None, where=None):
            del ids, where

    coordinated = ParallelStore()
    vector_store = ChromaVectorStore(tmp_path / "chroma", DeterministicEmbeddings)
    monkeypatch.setattr(vector_store, "_get_store", lambda embeddings_required=True: coordinated)
    failures: list[BaseException] = []

    def index(document_id: str) -> None:
        try:
            vector_store.index_chunks(
                document_id,
                f"{document_id}.md",
                [_chunk(f"chunk-{document_id}", document_id, 0, document_id)],
            )
        except BaseException as exc:
            failures.append(exc)

    first = Thread(target=index, args=("doc-a",))
    second = Thread(target=index, args=("doc-b",))
    first.start()
    assert coordinated.first_entered.wait(5)
    second.start()
    second_entered_before_release = coordinated.second_entered.wait(5)
    coordinated.release_first.set()
    first.join(5)
    second.join(5)

    assert second_entered_before_release
    assert failures == []
