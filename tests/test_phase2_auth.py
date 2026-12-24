import pytest
from datetime import timedelta
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.cache import cache
from apps.authentication.models import AdminSession

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def internal_headers():
    return {"HTTP_X_INTERNAL_TOKEN": settings.INTERNAL_API_TOKENS[0]}


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        username="admin",
        password="ValidAdminPassword123!",
        email="admin@create-studio.com",
    )


@pytest.mark.django_db
class TestPhase2Authentication:
    def test_login_success(self, client, internal_headers, admin_user):
        response = client.post(
            "/api/admin/auth/login",
            data={"username": "admin", "password": "ValidAdminPassword123!"},
            content_type="application/json",
            **internal_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert "expires_at" in data

        raw_token = data["token"]
        token_hash = AdminSession.hash_token(raw_token)
        session = AdminSession.objects.filter(token_hash=token_hash).first()
        assert session is not None
        assert session.user == admin_user
        assert session.is_active() is True

    def test_login_wrong_password_returns_uniform_error(self, client, internal_headers, admin_user):
        response = client.post(
            "/api/admin/auth/login",
            data={"username": "admin", "password": "WrongPassword!"},
            content_type="application/json",
            **internal_headers,
        )
        assert response.status_code == 400
        data = response.json()
        assert data["error_code"] == "invalid_credentials"
        assert data["message"] == "帳號或密碼錯誤"

    def test_login_user_not_found_anti_enumeration(self, client, internal_headers):
        # MUST M13: response status and message must be indistinguishable from wrong password
        response = client.post(
            "/api/admin/auth/login",
            data={"username": "nonexistent_admin", "password": "AnyPassword123!"},
            content_type="application/json",
            **internal_headers,
        )
        assert response.status_code == 400
        data = response.json()
        assert data["error_code"] == "invalid_credentials"
        assert data["message"] == "帳號或密碼錯誤"

    def test_login_brute_force_lockout_after_5_failures(self, client, internal_headers, admin_user):
        client_ip_header = {"HTTP_X_FORWARDED_FOR": "203.0.113.195"}
        headers = {**internal_headers, **client_ip_header}

        # First 5 failed attempts return 400
        for i in range(5):
            res = client.post(
                "/api/admin/auth/login",
                data={"username": "admin", "password": f"WrongAttempt{i}"},
                content_type="application/json",
                **headers,
            )
            assert res.status_code == 400, f"Attempt {i+1} should fail with 400"

        # 6th attempt must be throttled with 429
        res_lockout = client.post(
            "/api/admin/auth/login",
            data={"username": "admin", "password": "ValidAdminPassword123!"},
            content_type="application/json",
            **headers,
        )
        assert res_lockout.status_code == 429
        data = res_lockout.json()
        assert data["error_code"] == "throttled"
        assert "嘗試次數過多" in data["message"]

    def test_me_endpoint_requires_auth(self, client, internal_headers):
        response = client.get("/api/admin/auth/me", **internal_headers)
        assert response.status_code == 401

    def test_me_endpoint_with_valid_token(self, client, internal_headers, admin_user):
        session, token = AdminSession.create_session(admin_user)
        auth_header = {
            **internal_headers,
            "HTTP_AUTHORIZATION": f"Bearer {token}",
        }
        response = client.get("/api/admin/auth/me", **auth_header)
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "admin"
        assert data["email"] == "admin@create-studio.com"

    def test_logout_revokes_session(self, client, internal_headers, admin_user):
        session, token = AdminSession.create_session(admin_user)
        auth_header = {
            **internal_headers,
            "HTTP_AUTHORIZATION": f"Bearer {token}",
        }

        # Logout
        logout_res = client.post("/api/admin/auth/logout", **auth_header)
        assert logout_res.status_code == 200
        assert logout_res.json() == {"message": "已成功登出"}

        # Token is now revoked; calling /me should fail with 401
        me_res = client.get("/api/admin/auth/me", **auth_header)
        assert me_res.status_code == 401

    def test_session_idle_timeout(self, client, internal_headers, admin_user):
        session, token = AdminSession.create_session(admin_user)
        # Simulate last used 3 hours ago (idle timeout is 2 hours)
        past_time = timezone.now() - timedelta(hours=3)
        AdminSession.objects.filter(pk=session.pk).update(last_used_at=past_time)

        auth_header = {
            **internal_headers,
            "HTTP_AUTHORIZATION": f"Bearer {token}",
        }
        response = client.get("/api/admin/auth/me", **auth_header)
        assert response.status_code == 401
        assert "過期" in response.json()["message"]

    def test_session_absolute_expiry(self, client, internal_headers, admin_user):
        session, token = AdminSession.create_session(admin_user)
        # Simulate absolute expiration (7 days passed)
        past_time = timezone.now() - timedelta(days=1)
        AdminSession.objects.filter(pk=session.pk).update(expires_at=past_time)

        auth_header = {
            **internal_headers,
            "HTTP_AUTHORIZATION": f"Bearer {token}",
        }
        response = client.get("/api/admin/auth/me", **auth_header)
        assert response.status_code == 401
        assert "過期" in response.json()["message"]
