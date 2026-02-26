from __future__ import annotations

from dataclasses import dataclass

from packages.contracts import ErrorCode

from .types import ErrorSeverity


@dataclass(frozen=True, slots=True)
class ErrorDescriptor:
    code: ErrorCode
    http_status: int
    severity: ErrorSeverity
    user_message: str
    default_retriable: bool


ERROR_CATALOG: dict[ErrorCode, ErrorDescriptor] = {
    ErrorCode.AUDIO_DEVICE_UNAVAILABLE: ErrorDescriptor(
        code=ErrorCode.AUDIO_DEVICE_UNAVAILABLE,
        http_status=503,
        severity=ErrorSeverity.ERROR,
        user_message="未检测到可用音频设备，请检查系统音频设置后重试。",
        default_retriable=True,
    ),
    ErrorCode.NETWORK_UNAVAILABLE: ErrorDescriptor(
        code=ErrorCode.NETWORK_UNAVAILABLE,
        http_status=503,
        severity=ErrorSeverity.WARNING,
        user_message="网络不可用，请检查网络连接后重试。",
        default_retriable=True,
    ),
    ErrorCode.AUTH_INVALID: ErrorDescriptor(
        code=ErrorCode.AUTH_INVALID,
        http_status=401,
        severity=ErrorSeverity.WARNING,
        user_message="API 凭证无效，请检查并更新 API Key。",
        default_retriable=False,
    ),
    ErrorCode.PROVIDER_NOT_SUPPORTED: ErrorDescriptor(
        code=ErrorCode.PROVIDER_NOT_SUPPORTED,
        http_status=400,
        severity=ErrorSeverity.WARNING,
        user_message="当前提供方不受支持，请切换到受支持的服务提供方。",
        default_retriable=False,
    ),
    ErrorCode.MODEL_NOT_FOUND: ErrorDescriptor(
        code=ErrorCode.MODEL_NOT_FOUND,
        http_status=404,
        severity=ErrorSeverity.WARNING,
        user_message="未找到指定模型，请确认模型名称或先完成模型下载。",
        default_retriable=False,
    ),
    ErrorCode.VALIDATION_FAILED: ErrorDescriptor(
        code=ErrorCode.VALIDATION_FAILED,
        http_status=400,
        severity=ErrorSeverity.WARNING,
        user_message="请求参数不合法，请检查输入后重试。",
        default_retriable=False,
    ),
    ErrorCode.EXPORT_FAILED: ErrorDescriptor(
        code=ErrorCode.EXPORT_FAILED,
        http_status=500,
        severity=ErrorSeverity.ERROR,
        user_message="导出失败，请检查导出路径权限后重试。",
        default_retriable=False,
    ),
    ErrorCode.INTERNAL_ERROR: ErrorDescriptor(
        code=ErrorCode.INTERNAL_ERROR,
        http_status=500,
        severity=ErrorSeverity.ERROR,
        user_message="服务内部错误，请稍后重试。",
        default_retriable=False,
    ),
}
