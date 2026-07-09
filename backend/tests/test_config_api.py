"""Provider 配置 API 测试."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_provider_config_api_updates_and_reads_active_config(tmp_path):
    """更新后的配置应能被再次读取到, 但不会回显 API key."""
    client = TestClient(create_app(data_dir=tmp_path))

    response = client.put(
        "/api/config/provider",
        json={
            "provider_type": "openai",
            "model": "gpt-compatible",
            "base_url": "https://api.example.test/v1",
            "api_key": "sk-test",
        },
    )
    assert response.status_code == 200
    assert "api_key" not in response.json()
    assert response.json()["api_key_configured"] is True

    current = client.get("/api/config/provider")
    assert current.status_code == 200
    assert current.json()["model"] == "gpt-compatible"
    assert "api_key" not in current.json()


def test_provider_config_api_rejects_invalid_config(tmp_path):
    """无效配置应返回明确的业务错误."""
    client = TestClient(create_app(data_dir=tmp_path))

    response = client.put(
        "/api/config/provider",
        json={"provider_type": "openai", "model": ""},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_provider_config"


def test_provider_config_api_accepts_ollama_config(tmp_path):
    """Ollama 配置不需要 API key."""
    client = TestClient(create_app(data_dir=tmp_path))

    response = client.put(
        "/api/config/provider",
        json={
            "provider_type": "ollama",
            "model": "llama3.1",
            "base_url": "http://127.0.0.1:11434",
        },
    )

    assert response.status_code == 200
    assert response.json()["provider_type"] == "ollama"
