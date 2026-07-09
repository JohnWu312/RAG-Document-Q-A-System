"""Provider 配置接口, 负责读取和更新当前生效配置."""

from fastapi import APIRouter, Request

from app.schemas.config import ProviderConfigRead, ProviderConfigUpdate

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
