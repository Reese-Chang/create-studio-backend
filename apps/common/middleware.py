import hmac
import logging
from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger(__name__)


class InternalTokenMiddleware:
    """
    Middleware enforcing X-Internal-Token authentication on all /api/* routes.
    Supports multiple active tokens for zero-downtime key rotation.
    Fails with 401 and logs incident without recording the token content (MUST M12).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            client_token = request.headers.get("X-Internal-Token") or request.META.get("HTTP_X_INTERNAL_TOKEN")
            
            is_valid = False
            valid_tokens = getattr(settings, "INTERNAL_API_TOKENS", [])

            if client_token and valid_tokens:
                client_bytes = client_token.encode("utf-8")
                for valid_token in valid_tokens:
                    valid_bytes = valid_token.encode("utf-8")
                    if hmac.compare_digest(client_bytes, valid_bytes):
                        is_valid = True
                        break

            if not is_valid:
                client_ip = request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR")
                logger.warning(
                    "Internal Token validation failed for path: %s from IP: %s (token present: %s)",
                    request.path,
                    client_ip,
                    bool(client_token),
                )
                return JsonResponse(
                    {
                        "error_code": "unauthorized",
                        "message": "無效的內部通訊金鑰",
                        "fields": {},
                    },
                    status=401,
                )

        return self.get_response(request)
