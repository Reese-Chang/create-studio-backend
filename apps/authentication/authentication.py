from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from .models import AdminSession


class AdminSessionAuthentication(BaseAuthentication):
    """
    Custom DRF Authentication class verifying Bearer Session Token.
    Hashes the provided token with SHA-256 and validates against active AdminSession in DB.
    Updates last_used_at on successful verification.
    """

    def authenticate_header(self, request):
        return 'Bearer realm="api"'

    def authenticate(self, request):
        auth = get_authorization_header(request).split()

        if not auth:
            return None

        if auth[0].lower() != b"bearer":
            return None

        if len(auth) == 1:
            raise AuthenticationFailed("憑證格式錯誤：缺少 Bearer Token")
        elif len(auth) > 2:
            raise AuthenticationFailed("憑證格式錯誤：Token 包含多餘空格")

        try:
            token = auth[1].decode("utf-8")
        except UnicodeError:
            raise AuthenticationFailed("憑證字元編碼錯誤")

        token_hash = AdminSession.hash_token(token)

        try:
            session = AdminSession.objects.select_related("user").get(token_hash=token_hash)
        except AdminSession.DoesNotExist:
            raise AuthenticationFailed("無效或已撤銷的登入憑證")

        if not session.is_active():
            raise AuthenticationFailed("登入憑證已過期，請重新登入")

        # Update last_used_at to maintain rolling idle timeout
        session.last_used_at = timezone.now()
        session.save(update_fields=["last_used_at"])

        # Attach session to request for logout or auditing
        request.admin_session = session

        return (session.user, session)


from drf_spectacular.extensions import OpenApiAuthenticationExtension


class AdminSessionScheme(OpenApiAuthenticationExtension):
    target_class = "apps.authentication.authentication.AdminSessionAuthentication"
    name = "AdminSessionAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "OpaqueToken",
            "description": "Admin Session Token obtained from /api/admin/auth/login",
        }

