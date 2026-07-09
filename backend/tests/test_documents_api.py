"""文档管理 API 测试."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_upload_list_detail_and_delete_document(tmp_path):
    """覆盖文档上传、列表、详情和删除的完整链路."""
    client = TestClient(create_app(data_dir=tmp_path))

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
        files={"file": ("guide.pdf", b"%PDF", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_document_format"
