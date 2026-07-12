"""Provider 配置 API 测试."""

from fastapi.testclient import TestClient

from app.main import create_app


class DeterministicEmbeddings:
    """避免 Embedding 配置接口测试调用真实外部服务."""

    def __init__(self, **_kwargs):
        pass

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        return [float(bool(text)), 1.0]


def test_embedding_config_api_updates_and_reads_verified_config(tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.config_service.OpenAIEmbeddings", DeterministicEmbeddings)
    client = TestClient(create_app(data_dir=tmp_path))

    response = client.put(
        "/api/config/embedding",
        json={
            "model": "embedding-3",
            "base_url": "https://api.example.test/v1",
            "api_key": "embedding-secret",
        },
    )

    assert response.status_code == 200
    assert response.json()["verified"] is True
    assert response.json()["api_key_configured"] is True
    assert "api_key" not in response.json()

    current = client.get("/api/config/embedding")
    assert current.status_code == 200
    assert current.json()["model"] == "embedding-3"
    assert current.json()["verified"] is True
    assert "api_key" not in current.json()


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


def test_provider_config_api_rejects_local_config_without_base_url(tmp_path):
    """本地 provider 缺少连接地址时 API 必须拒绝且不替换原配置."""
    client = TestClient(create_app(data_dir=tmp_path))
    valid = client.put(
        "/api/config/provider",
        json={
            "provider_type": "ollama",
            "model": "llama3.1",
            "base_url": "http://127.0.0.1:11434",
        },
    )

    response = client.put(
        "/api/config/provider",
        json={"provider_type": "local", "model": "qwen-local", "base_url": ""},
    )

    assert valid.status_code == 200
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_provider_config"
    current = client.get("/api/config/provider").json()
    assert current["provider_type"] == "ollama"
    assert current["base_url"] == "http://127.0.0.1:11434"
