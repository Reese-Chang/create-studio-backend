import pytest
from django.test import Client
from django.conf import settings


@pytest.fixture
def client():
    return Client()


@pytest.mark.django_db
class TestPhase1Skeleton:
    # 存取 /health/ 健康檢查 ➔ 不需要 Token，收到 200（通過 ✅）
    def test_health_check_does_not_require_token(self, client):
        response = client.get("/health/")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    # 存取 /api/public/banner-slides 但不帶 Token ➔ 收到 401（通過 ✅）
    def test_api_without_token_returns_401_unauthorized(self, client):
        response = client.get("/api/public/banner-slides")
        assert response.status_code == 401
        data = response.json()
        assert data["error_code"] == "unauthorized"
        assert "無效的內部通訊金鑰" in data["message"]
        assert data["fields"] == {}

    # 存取 /api/public/banner-slides 帶錯 token ➔ 收到 401（通過 ✅）
    def test_api_with_invalid_token_returns_401(self, client):
        response = client.get(
            "/api/public/banner-slides",
            headers={"x-internal-token": "wrong-token-value"},
        )
        assert response.status_code == 401
        data = response.json()
        assert data["error_code"] == "unauthorized"

    # 存取 /api/public/banner-slides 帶正確 primary token ➔ 回 200 且內容是 list（通過 ✅）
    def test_api_with_primary_token_returns_200(self, client):
        primary_token = settings.INTERNAL_API_TOKENS[0]
        response = client.get(
            "/api/public/banner-slides",
            headers={"x-internal-token": primary_token},
        )
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    # 存取 /api/public/banner-slides 帶第二個 token ➔ 回 200（通過 ✅）
    def test_api_with_secondary_token_returns_200_key_rotation(self, client):
        assert len(settings.INTERNAL_API_TOKENS) >= 2, "Need at least 2 tokens for rotation test"
        secondary_token = settings.INTERNAL_API_TOKENS[1]
        response = client.get(
            "/api/public/banner-slides",
            headers={"x-internal-token": secondary_token},
        )
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    # 內建 admin 路由未掛載，存取 /admin/ 會回 404（通過 ✅）
    def test_django_builtin_admin_is_disabled(self, client):
        # Must return 404 since admin is not mounted
        response = client.get("/admin/")
        assert response.status_code == 404

    # schema 路由可以拿到 openapi.yaml（通過 ✅）
    def test_schema_endpoint_accessible(self, client):
        response = client.get("/schema/")
        assert response.status_code == 200
