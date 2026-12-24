import logging
from django.conf import settings
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import (
    ValidationError,
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    NotFound,
    MethodNotAllowed,
    Throttled,
)

logger = logging.getLogger(__name__)


def _format_error_fields(data):
    """
    Normalizes DRF error details into { field_name: [err1, err2] }.
    """
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if isinstance(value, list):
                result[key] = [str(item) for item in value]
            elif isinstance(value, dict):
                result[key] = [str(v) for v in value.values()]
            else:
                result[key] = [str(value)]
        return result
    elif isinstance(data, list):
        return {"non_field_errors": [str(item) for item in data]}
    return {"detail": [str(data)]}


def custom_exception_handler(exc, context):
    """
    Standardized DRF Exception Handler.
    Produces format:
    {
        "error_code": str,
        "message": str,
        "fields": dict[str, list[str]]
    }
    """
    response = exception_handler(exc, context)

    if response is not None:
        fields = {}
        error_code = getattr(exc, "error_code", None)
        message = getattr(exc, "detail", "發生錯誤，請稍後再試")

        if isinstance(exc, ValidationError):
            # Extract error_code from exc or codes
            codes = exc.get_codes() if hasattr(exc, "get_codes") else {}
            if getattr(exc, "error_code", None):
                error_code = exc.error_code
            elif isinstance(codes, dict):
                flat_codes = [c for sub in codes.values() for c in (sub if isinstance(sub, list) else [sub])]
                if "last_active_slide" in flat_codes:
                    error_code = "last_active_slide"
                elif flat_codes:
                    error_code = flat_codes[0]
            elif isinstance(codes, list) and codes:
                error_code = codes[0]

            error_code = error_code or "validation_error"

            if isinstance(response.data, dict) and "detail" in response.data:
                message = str(response.data["detail"])
            elif isinstance(response.data, str):
                message = response.data
            else:
                message = "輸入資料有誤，請檢查後重試"

            fields = _format_error_fields(response.data)
        elif isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            error_code = error_code or "authentication_failed"
            if isinstance(response.data, dict) and "detail" in response.data:
                message = str(response.data["detail"])
            elif isinstance(response.data, str):
                message = response.data
            else:
                message = "身分驗證失敗，請重新登入"
        elif isinstance(exc, PermissionDenied):
            error_code = error_code or "permission_denied"
            message = "沒有權限執行此操作"
        elif isinstance(exc, NotFound):
            error_code = error_code or "not_found"
            message = "找不到請求的資源"
        elif isinstance(exc, MethodNotAllowed):
            error_code = error_code or "method_not_allowed"
            message = "不支援此 HTTP 方法"
        elif isinstance(exc, Throttled):
            error_code = error_code or "throttled"
            message = f"嘗試次數過多，請於 {exc.wait or 60} 秒後再試"
        else:
            error_code = error_code or "bad_request"
            if isinstance(response.data, dict) and "detail" in response.data:
                message = str(response.data["detail"])
            elif isinstance(response.data, str):
                message = response.data

        response.data = {
            "error_code": error_code,
            "message": message,
            "fields": fields,
        }
        return response

    # Unhandled Exception (500)
    logger.exception("Unhandled server exception in request: %s", context.get("request"))

    return Response(
        {
            "error_code": "internal_server_error",
            "message": "伺服器內部錯誤，請稍後再試",
            "fields": {},
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
