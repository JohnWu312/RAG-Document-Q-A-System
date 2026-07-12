"""Provider 配置接口, 负责读取和更新当前生效配置."""

from fastapi import APIRouter, Request

from app.schemas.config import (
    EmbeddingConfigRead,
    EmbeddingConfigUpdate,
    ProviderConfigRead,
    ProviderConfigUpdate,
)

router = APIRouter(prefix="/api/config", tags=["config"])


def _service(request: Request):
    """统一从请求上下文获取配置服务."""
    return request.app.state.config_service


@router.get("/provider", response_model=ProviderConfigRead)
def get_provider_config(request: Request) -> ProviderConfigRead:
    """读取当前激活的 provider 配置."""
    return _service(request).get_provider_config()


@router.put("/provider", response_model=ProviderConfigRead)
def update_provider_config(
    request: Request,
    update: ProviderConfigUpdate,
) -> ProviderConfigRead:
    """更新当前激活的 provider 配置."""
    return _service(request).update_provider_config(update)


@router.get("/embedding", response_model=EmbeddingConfigRead)
def get_embedding_config(request: Request) -> EmbeddingConfigRead:
    """读取当前 Embedding 配置状态."""
    return _service(request).get_embedding_config()


@router.put("/embedding", response_model=EmbeddingConfigRead)
def update_embedding_config(
    request: Request,
    update: EmbeddingConfigUpdate,
) -> EmbeddingConfigRead:
    """保存配置后立即为默认示例文档建立向量索引."""
    saved = _service(request).update_embedding_config(update)
    try:
        request.app.state.document_service.initialize_default_documents()
    except Exception:
        _service(request).invalidate_embedding_verification()
        raise
    return saved
