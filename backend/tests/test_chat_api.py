"""聊天 API 测试, 覆盖普通问答和流式问答."""

import json

from conftest import configure_test_chat
from fastapi.testclient import TestClient

from app.core.errors import InvalidProviderConfig
from app.main import create_app
from app.schemas.config import ProviderConfigUpdate


def test_chat_api_returns_answer_with_citations(tmp_path):
    """普通问答应返回会话 ID 和引用片段."""
    client = TestClient(configure_test_chat(create_app(data_dir=tmp_path)))
    client.post(
        "/api/documents",
        files={"file": ("guide.md", b"RAG uses retrieved context.", "text/markdown")},
    )

    response = client.post("/api/chat", json={"question": "RAG uses what?"})

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"]
    assert body["citations"]


def test_stream_chat_api_returns_sse_events(tmp_path):
    """流式接口应返回 SSE 事件文本."""
    client = TestClient(configure_test_chat(create_app(data_dir=tmp_path)))
    client.post(
        "/api/documents",
        files={"file": ("guide.txt", b"Streaming returns chunks.", "text/plain")},
    )

    response = client.post("/api/chat/stream", json={"question": "streaming?"})

    assert response.status_code == 200
    assert "event: delta" in response.text
    assert "event: done" in response.text


def test_chat_api_uses_initialized_provider_config(tmp_path):
    """聊天 API 只需要问题文本, provider 由初始化配置接口提供."""
    app = configure_test_chat(create_app(data_dir=tmp_path))
    client = TestClient(app)
    client.put(
        "/api/config/provider",
        json={"provider_type": "local", "model": "test-chat"},
    )
    client.post(
        "/api/documents",
        files={"file": ("guide.md", b"RAG uses retrieved context.", "text/markdown")},
    )

    response = client.post("/api/chat", json={"question": "RAG uses what?"})

    assert response.status_code == 200
    assert response.json()["answer"]


def test_chat_api_redacts_api_key_from_provider_error(tmp_path):
    """普通问答错误响应和可查询日志都不得泄露当前 API Key."""
    secret = "sk-api-secret"

    class BrokenModel:
        def invoke(self, _messages):
            raise RuntimeError(f"request failed with {secret}")

        def stream(self, _messages):
            return iter(())

    app = configure_test_chat(create_app(data_dir=tmp_path), BrokenModel())
    app.state.config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="openai",
            model="secret-model",
            api_key=secret,
        )
    )
    client = TestClient(app)

    response = client.post("/api/chat", json={"question": "fail safely"})
    list_response = client.get("/api/logs/qa")

    assert response.status_code == 502
    assert secret not in response.text
    assert secret not in list_response.text


def test_chat_api_persists_safe_trace_when_retrieval_fails(tmp_path):
    """普通问答检索失败时应返回稳定项目错误并保存脱敏 trace."""
    secret = "sk-retrieval-secret"

    class BrokenVectorStore:
        def retrieve(self, _question, _document_ids):
            raise RuntimeError(f"chroma connection failed with api_key={secret}")

    app = configure_test_chat(create_app(data_dir=tmp_path))
    app.state.config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="openai",
            model="secret-model",
            api_key=secret,
        )
    )
    app.state.chat_service.vector_store = BrokenVectorStore()
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post("/api/chat", json={"question": "retrieve safely"})
    logs = client.get("/api/logs/qa").json()["items"]

    assert response.status_code == 502
    assert response.json()["code"] == "provider_invocation_error"
    assert response.json()["message"] == "Document retrieval failed"
    assert len(logs) == 1
    detail = client.get(f"/api/logs/qa/{logs[0]['id']}").json()
    assert secret not in response.text
    assert secret not in json.dumps(detail)
    assert detail["trace"]["provider"] == {
        "type": "openai",
        "model": "secret-model",
    }
    assert detail["trace"]["retrieved_chunks"] == []
    assert detail["trace"]["messages"] == []
    assert detail["trace"]["error"] == "Document retrieval failed"


def test_stream_chat_api_emits_safe_log_id_when_retrieval_fails(tmp_path):
    """SSE 检索失败时也必须发送带 log_id 的脱敏 error 事件."""
    secret = "sk-stream-retrieval-secret"

    class BrokenVectorStore:
        def retrieve(self, _question, _document_ids):
            raise RuntimeError(f"chroma timeout at private-host api_key={secret}")

    app = configure_test_chat(create_app(data_dir=tmp_path))
    app.state.config_service.update_provider_config(
        ProviderConfigUpdate(
            provider_type="openai",
            model="secret-stream-model",
            api_key=secret,
        )
    )
    app.state.chat_service.vector_store = BrokenVectorStore()
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post("/api/chat/stream", json={"question": "retrieve stream safely"})

    assert response.status_code == 200
    assert "event: error" in response.text
    payload_text = response.text.split("data: ", maxsplit=1)[1].split("\n", maxsplit=1)[0]
    payload = json.loads(payload_text)
    assert payload["message"] == "Document retrieval failed"
    assert payload["log_id"]
    detail = client.get(f"/api/logs/qa/{payload['log_id']}").json()
    assert secret not in response.text
    assert secret not in json.dumps(detail)
    assert detail["trace"]["error"] == "Document retrieval failed"


def test_chat_api_persists_trace_and_preserves_project_error_status(tmp_path):
    """统一失败收口写 trace 后仍应保留项目 ApiError 的状态码语义."""

    class InvalidFactory:
        def create_chat_model(self, _config):
            raise InvalidProviderConfig("Configured provider is unavailable")

    app = configure_test_chat(create_app(data_dir=tmp_path))
    app.state.chat_service.provider_factory = InvalidFactory()
    client = TestClient(app)

    response = client.post("/api/chat", json={"question": "preserve status"})
    logs = client.get("/api/logs/qa").json()["items"]

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_provider_config"
    assert response.json()["message"] == "Configured provider is unavailable"
    assert len(logs) == 1
    detail = client.get(f"/api/logs/qa/{logs[0]['id']}").json()
    assert detail["trace"]["error"] == "Configured provider is unavailable"
