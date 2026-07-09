"""后端最小闭环测试: 上传文档 -> 提问 -> 查看日志."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_document_qa_api_flow(tmp_path):
    """确认文档问答主流程可以从头到尾跑通."""
    client = TestClient(create_app(data_dir=tmp_path))

    upload = client.post(
        "/api/documents",
        files={"file": ("guide.md", b"# RAG\nRAG uses retrieved context.", "text/markdown")},
    )
    assert upload.status_code == 200

    chat = client.post("/api/chat", json={"question": "RAG uses what?"})
    assert chat.status_code == 200
    assert chat.json()["citations"]

    logs = client.get("/api/logs/qa")
    assert logs.status_code == 200
    assert logs.json()["items"]
