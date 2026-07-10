"""健康检查接口测试."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_returns_ok():
    """确认服务启动后, 最基础的健康检查接口可用."""
    client = TestClient(create_app())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_frontend_origin_can_call_api():
    client = TestClient(create_app())

    response = client.options(
        "/api/config/provider",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
