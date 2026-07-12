"""问答日志 API 测试."""

from conftest import configure_test_chat
from fastapi.testclient import TestClient

from app.main import create_app


def test_logs_api_returns_completed_qa_logs(tmp_path):
    """完成一次问答后, 日志接口应返回对应记录."""
    client = TestClient(configure_test_chat(create_app(data_dir=tmp_path)))
    content = b"RAG uses retrieved context. " + (b"x" * 240) + b" full-body-tail"
    client.post(
        "/api/documents",
        files={"file": ("guide.md", content, "text/markdown")},
    )
    chat_response = client.post("/api/chat", json={"question": "RAG uses what?"})

    response = client.get("/api/logs/qa")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["question"] == "RAG uses what?"
    assert "trace" not in item
    assert "full-body-tail" not in response.text

    detail = client.get(f"/api/logs/qa/{chat_response.json()['log_id']}")

    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["trace"]["retrieval_query"] == "RAG uses what?"
    assert detail_body["trace"]["retrieved_chunks"][0]["content"].endswith("full-body-tail")
    assert detail_body["trace"]["messages"][-1] == {
        "role": "user",
        "content": "RAG uses what?",
    }


def test_logs_detail_api_returns_stable_not_found(tmp_path):
    """不存在的日志详情应返回稳定 404 业务错误."""
    client = TestClient(configure_test_chat(create_app(data_dir=tmp_path)))

    response = client.get("/api/logs/qa/missing-log")

    assert response.status_code == 404
    assert response.json() == {
        "code": "qa_log_not_found",
        "message": "Q&A log not found",
        "details": {},
    }
