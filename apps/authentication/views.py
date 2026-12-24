import logging
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from drf_spectacular.utils import extend_schema
from apps.common.serializers import ErrorResponseSerializer
from .serializers import (
    LoginRequestSerializer,
    LoginResponseSerializer,
    AdminUserSerializer,
    MessageResponseSerializer,
)
from .models import AdminSession
from .throttling import (
    get_client_ip,
    check_login_lockout,
    record_login_failure,
    clear_login_failures,
)

logger = logging.getLogger(__name__)
User = get_user_model()

# Precomputed dummy hash for constant-time password check when user does not exist (MUST M13)
DUMMY_PASSWORD_HASH = make_password("dummy-password-for-anti-enumeration")


class LoginView(APIView):
    """
    POST /api/admin/auth/login
    Authenticates the admin and returns an opaque session token.
    Protected against brute-force (throttled) and username enumeration (constant-time check).
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="Admin Login",
        request=LoginRequestSerializer,
        responses={
            200: LoginResponseSerializer,
            400: ErrorResponseSerializer,
            429: ErrorResponseSerializer,
        },
        tags=["Admin Auth"],
    )
    def post(self, request):
        serializer = LoginRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "請輸入帳號與密碼",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        username = serializer.validated_data["username"]
        password = serializer.validated_data["password"]
        client_ip = get_client_ip(request)

        # 1. Check brute force lockout
        check_login_lockout(username, client_ip)

        # 2. Query user
        try:
            user = User.objects.get(username=username)
            password_valid = user.check_password(password)
        except User.DoesNotExist:
            # MUST M13: Run password check on dummy hash to consume identical CPU cycles
            check_password(password, DUMMY_PASSWORD_HASH)
            password_valid = False
            user = None

        if not password_valid or user is None or not user.is_active:
            record_login_failure(username, client_ip)
            logger.warning(
                "Failed admin login attempt for username: %s from IP: %s",
                username,
                client_ip,
            )
            return Response(
                {
                    "error_code": "invalid_credentials",
                    "message": "帳號或密碼錯誤",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 3. Successful login
        clear_login_failures(username, client_ip)
        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])

        session, raw_token = AdminSession.create_session(user)
        logger.info("Admin user logged in successfully: %s from IP: %s", username, client_ip)

        return Response(
            {
                "token": raw_token,
                "expires_at": session.expires_at,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """
    POST /api/admin/auth/logout
    Revokes the current AdminSession.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Admin Logout",
        request=None,
        responses={
            200: MessageResponseSerializer,
            401: ErrorResponseSerializer,
        },
        tags=["Admin Auth"],
    )
    def post(self, request):
        session = getattr(request, "admin_session", None)
        if session:
            session.revoke()
            logger.info("Admin session revoked: %s for user: %s", session.id, request.user.username)

        return Response({"message": "已成功登出"}, status=status.HTTP_200_OK)


class MeView(APIView):
    """
    GET /api/admin/auth/me
    Retrieves the currently authenticated admin user details.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get Current Admin User",
        responses={
            200: AdminUserSerializer,
            401: ErrorResponseSerializer,
        },
        tags=["Admin Auth"],
    )
    def get(self, request):
        serializer = AdminUserSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)
