"""项目里的业务异常定义, 路由层会统一把它们映射成 HTTP 错误."""

from typing import Any


class ApiError(Exception):
    """所有业务异常的基类, 统一携带状态码和错误码."""
    status_code = 400
    code = "api_error"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class InvalidDocumentFormat(ApiError):
    """上传文件格式或内容不符合要求."""
    status_code = 400
    code = "invalid_document_format"


class DocumentNotFound(ApiError):
    """请求的文档不存在或已经被删除."""
    status_code = 404
    code = "document_not_found"


class InvalidProviderConfig(ApiError):
    """provider 配置本身不合法."""
    status_code = 422
    code = "invalid_provider_config"


class InvalidEmbeddingConfig(ApiError):
    """Embedding 配置缺失或无法通过连通性验证."""
    status_code = 422
    code = "invalid_embedding_config"


class ProviderInvocationError(ApiError):
    """调用外部模型服务失败."""
    status_code = 502
    code = "provider_invocation_error"


class QALogNotFound(ApiError):
    """请求的问答日志不存在."""

    status_code = 404
    code = "qa_log_not_found"
