import pytest
from unittest.mock import patch
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from apps.authentication.models import AdminSession
from apps.content.models import ServiceItem

User = get_user_model()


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
        password="ValidPassword123!",
    )


@pytest.fixture
def auth_headers(admin_user, internal_headers):
    session, token = AdminSession.create_session(admin_user)
    return {
        **internal_headers,
        "HTTP_AUTHORIZATION": f"Bearer {token}",
    }


@pytest.mark.django_db(transaction=True)
class TestServiceContent:
    @patch("apps.common.services.revalidation.requests.post")
    def test_services_crud_and_reorder(self, mock_revalidate_post, client, auth_headers, internal_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Unauthorized request without session token returns 401
        res = client.get("/api/admin/services", **internal_headers)
        assert res.status_code == 401

        # 2. Create service item
        res = client.post(
            "/api/admin/services",
            data={
                "name": "半永久霧眉 / 飄眉",
                "description": "依照五官比例與日常風格量身設計。",
                "price": "5,000",
                "images": [
                    {"image_id": "demo-hero-banner-1", "image_alt": "眉型設計封面"},
                    {"image_id": "demo-hero-banner-2", "image_alt": "細節展示"},
                ],
                "sort_order": 1,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        service_1_id = res.json()["id"]
        assert res.json()["name"] == "半永久霧眉 / 飄眉"
        assert len(res.json()["images"]) == 2

        # 3. Create second service item
        res = client.post(
            "/api/admin/services",
            data={
                "name": "美睫設計",
                "description": "自然有神。",
                "price": "3,000",
                "images": [],
                "sort_order": 2,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        service_2_id = res.json()["id"]

        # 4. List admin services
        res = client.get("/api/admin/services", **auth_headers)
        assert res.status_code == 200
        assert len(res.json()) == 2

        # 5. Partial update (toggle active, change price)
        res = client.patch(
            f"/api/admin/services/{service_2_id}",
            data={"price": "3,500", "is_active": False},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        assert res.json()["price"] == "3,500"
        assert res.json()["is_active"] is False

        # 6. Reorder services
        res = client.post(
            "/api/admin/services/reorder",
            data={"ids": [service_2_id, service_1_id]},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        assert res.json()[0]["id"] == service_2_id
        assert res.json()[0]["sort_order"] == 0
        assert res.json()[1]["id"] == service_1_id
        assert res.json()[1]["sort_order"] == 1

        # 7. Public endpoint lists only active services
        res = client.get("/api/public/services", **internal_headers)
        assert res.status_code == 200
        public_items = res.json()
        assert len(public_items) == 1
        assert public_items[0]["id"] == service_1_id
        assert public_items[0]["name"] == "半永久霧眉 / 飄眉"

        # 8. Delete service
        res = client.delete(f"/api/admin/services/{service_1_id}", **auth_headers)
        assert res.status_code == 204
        assert ServiceItem.objects.filter(id=service_1_id).count() == 0

    def test_validation_name_required(self, client, auth_headers):
        res = client.post(
            "/api/admin/services",
            data={"name": "   ", "price": "1,000"},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 400
        assert "name" in res.json()["fields"]
