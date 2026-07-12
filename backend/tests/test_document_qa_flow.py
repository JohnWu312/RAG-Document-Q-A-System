"""后端最小闭环测试: 上传文档 -> 提问 -> 查看日志."""

from pathlib import Path

from fastapi.testclient import TestClient

from app import main
from app.main import create_app


def test_default_data_directory_is_inside_backend_directory():
    """生产环境 Chroma 数据写入 backend/.data, 不依赖启动工作目录."""
    expected = Path(__file__).resolve().parents[1] / ".data"

    assert getattr(main, "_default_data_dir", None) is not None
    assert main._default_data_dir() == expected


class DeterministicEmbeddings:
    """为 API 流程测试提供稳定的本地向量."""

    def __init__(self, **_kwargs):
        pass

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        lowered = text.lower()
        return [float("rag" in lowered), float("context" in lowered)]


class FakeChatModel:
    """避免端到端测试调用外部聊天服务."""

    def invoke(self, _messages):
        return "RAG uses retrieved context."


class FakeProviderFactory:
    """返回固定聊天模型, 保持测试聚焦于文档检索流程."""

    def create_chat_model(self, _config):
        return FakeChatModel()


def test_document_qa_api_flow(tmp_path, monkeypatch):
    """确认文档问答主流程可以从头到尾跑通."""
    monkeypatch.setattr("app.services.config_service.OpenAIEmbeddings", DeterministicEmbeddings)
    app = create_app(data_dir=tmp_path)
    app.state.chat_service.provider_factory = FakeProviderFactory()
    client = TestClient(app)

    embedding_config = client.put(
        "/api/config/embedding",
        json={
            "model": "test-embedding",
            "base_url": "https://example.test/v1",
            "api_key": "embedding-secret",
        },
    )
    assert embedding_config.status_code == 200

    provider_config = client.put(
        "/api/config/provider",
        json={
            "provider_type": "local",
            "model": "test-chat",
            "base_url": "http://127.0.0.1:11434",
        },
    )
    assert provider_config.status_code == 200

    upload = client.post(
        "/api/documents",
        files={"file": ("guide.md", b"# RAG\nRAG uses retrieved context.", "text/markdown")},
    )
    assert upload.status_code == 200
    document_id = upload.json()["id"]

    rebuilt = client.post(f"/api/documents/{document_id}/rebuild")
    assert rebuilt.status_code == 200
    assert rebuilt.json() == {"document_id": document_id, "status": "rebuilt"}

    rebuilt_all = client.post("/api/documents/rebuild")
    assert rebuilt_all.status_code == 200
    rebuilt_all_body = rebuilt_all.json()
    assert document_id in rebuilt_all_body["succeeded_document_ids"]
    assert len(rebuilt_all_body["succeeded_document_ids"]) == 2
    assert rebuilt_all_body["failed_documents"] == {}

    chat = client.post("/api/chat", json={"question": "RAG uses what?"})
    assert chat.status_code == 200
    assert chat.json()["citations"]

    logs = client.get("/api/logs/qa")
    assert logs.status_code == 200
    assert logs.json()["items"]
