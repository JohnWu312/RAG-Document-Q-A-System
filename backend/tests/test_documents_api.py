"""文档管理 API 测试."""

from conftest import FakeEmbeddingGate, FakeVectorStore
from fastapi.testclient import TestClient

from app.main import create_app


class DeterministicEmbeddings:
    """避免文档 API 测试调用外部 Embedding 服务."""

    def __init__(self, **_kwargs):
        pass

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        return [float("rag" in text.lower()), 1.0]


def _verify_embedding(client: TestClient, monkeypatch) -> None:
    """为需要真实文档写入的 API 测试建立已验证 Embedding 配置."""
    monkeypatch.setattr("app.services.config_service.OpenAIEmbeddings", DeterministicEmbeddings)
    response = client.put(
        "/api/config/embedding",
        json={
            "model": "test-embedding",
            "base_url": "https://example.test/v1",
            "api_key": "embedding-secret",
        },
    )
    assert response.status_code == 200


def test_upload_list_detail_and_delete_document(tmp_path, monkeypatch):
    """覆盖文档上传、列表、详情和删除的完整链路."""
    client = TestClient(create_app(data_dir=tmp_path))
    _verify_embedding(client, monkeypatch)

    upload = client.post(
        "/api/documents",
        files={"file": ("guide.md", b"# RAG\nRAG uses retrieved context.", "text/markdown")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    listed = client.get("/api/documents")
    assert listed.status_code == 200
    assert listed.json()["items"][0]["id"] == document_id

    detail = client.get(f"/api/documents/{document_id}")
    assert detail.status_code == 200
    assert detail.json()["chunks"]

    deleted = client.delete(f"/api/documents/{document_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"status": "deleted"}


def test_upload_rejects_unsupported_file(tmp_path):
    """不支持的文件类型应被拒绝."""
    client = TestClient(create_app(data_dir=tmp_path))

    response = client.post(
        "/api/documents",
        files={"file": ("guide.xlsx", b"not an Excel workbook", "application/vnd.ms-excel")},
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_document_format"


def test_initialize_default_documents_after_embedding_verification(tmp_path, monkeypatch):
    """默认示例文档仅在 Embedding 验证成功后才可从磁盘初始化。"""
    default_documents_dir = tmp_path / "example"
    default_documents_dir.mkdir()
    (default_documents_dir / "小米Mimo CodingPlan.md").write_text("# 小米\n\n向量检索示例。", encoding="utf-8")
    client = TestClient(create_app(data_dir=tmp_path, default_documents_dir=default_documents_dir))
    _verify_embedding(client, monkeypatch)

    response = client.post("/api/documents/initialize-defaults")

    assert response.status_code == 200
    assert [document["filename"] for document in response.json()["items"]] == [
        "小米Mimo CodingPlan.md",
    ]


def test_upload_rejects_unverified_embedding_without_writes(tmp_path):
    """上传接口未验证 Embedding 时应返回 422, 且不产生任何写入."""
    app = create_app(data_dir=tmp_path)
    vector_store = FakeVectorStore()
    app.state.document_service.vector_store = vector_store
    client = TestClient(app)

    response = client.post(
        "/api/documents",
        files={"file": ("guide.md", b"# RAG\nRAG uses context.", "text/markdown")},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_embedding_config"
    assert app.state.document_repository.list_documents() == []
    assert app.state.document_repository.list_chunks() == []
    assert vector_store.chunks == []


def test_rebuild_endpoints_return_single_and_batch_contracts(tmp_path):
    """单文档和全量重建接口应返回稳定的响应结构."""
    app = create_app(data_dir=tmp_path)
    documents = app.state.document_repository
    first = documents.create_document("first.txt", "txt", 5, "first-hash", "ready")
    second = documents.create_document("second.txt", "txt", 6, "second-hash", "ready")
    documents.add_chunks(first.id, ["first chunk"])
    documents.add_chunks(second.id, ["second chunk"])
    vector_store = FakeVectorStore()
    app.state.document_service.vector_store = vector_store
    app.state.document_service.embedding_gate = FakeEmbeddingGate()
    client = TestClient(app)

    single = client.post(f"/api/documents/{first.id}/rebuild")
    rebuilt_all = client.post("/api/documents/rebuild")

    assert single.status_code == 200
    assert single.json() == {"document_id": first.id, "status": "rebuilt"}
    assert rebuilt_all.status_code == 200
    assert set(rebuilt_all.json()["succeeded_document_ids"]) == {first.id, second.id}
    assert rebuilt_all.json()["failed_documents"] == {}


def test_rebuild_endpoints_reject_unverified_embedding_without_vector_changes(tmp_path):
    """未验证 Embedding 时, 两个重建接口都不得修改现有向量."""
    app = create_app(data_dir=tmp_path)
    documents = app.state.document_repository
    document = documents.create_document("guide.txt", "txt", 5, "hash", "ready")
    chunks = documents.add_chunks(document.id, ["existing vector content"])
    vector_store = FakeVectorStore()
    vector_store.index_chunks(document.id, document.filename, chunks)
    app.state.document_service.vector_store = vector_store
    original_chunks = list(vector_store.chunks)
    client = TestClient(app)

    single = client.post(f"/api/documents/{document.id}/rebuild")
    rebuilt_all = client.post("/api/documents/rebuild")

    assert single.status_code == 422
    assert single.json()["code"] == "invalid_embedding_config"
    assert rebuilt_all.status_code == 422
    assert rebuilt_all.json()["code"] == "invalid_embedding_config"
    assert vector_store.chunks == original_chunks
