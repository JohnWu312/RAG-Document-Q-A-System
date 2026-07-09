"""问答日志 API 测试."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_logs_api_returns_completed_qa_logs(tmp_path):
    """完成一次问答后, 日志接口应返回对应记录."""
    client = TestClient(create_app(data_dir=tmp_path))
    client.post(
        "/api/documents",
        files={"file": ("guide.md", b"RAG uses retrieved context.", "text/markdown")},
    )
    client.post("/api/chat", json={"question": "RAG uses what?"})

    response = client.get("/api/logs/qa")

    assert response.status_code == 200
    assert response.json()["items"][0]["question"] == "RAG uses what?"
