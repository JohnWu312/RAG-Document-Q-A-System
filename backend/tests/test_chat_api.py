"""聊天 API 测试, 覆盖普通问答和流式问答."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_chat_api_returns_answer_with_citations(tmp_path):
    """普通问答应返回会话 ID 和引用片段."""
    client = TestClient(create_app(data_dir=tmp_path))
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
    client = TestClient(create_app(data_dir=tmp_path))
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
    client = TestClient(create_app(data_dir=tmp_path))
    client.put(
        "/api/config/provider",
        json={"provider_type": "fake", "model": "fake-chat"},
    )
    client.post(
        "/api/documents",
        files={"file": ("guide.md", b"RAG uses retrieved context.", "text/markdown")},
    )

    response = client.post("/api/chat", json={"question": "RAG uses what?"})

    assert response.status_code == 200
    assert response.json()["answer"]
