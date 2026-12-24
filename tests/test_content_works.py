import pytest
from unittest.mock import patch
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from apps.authentication.models import AdminSession
from apps.content.models import WorkItem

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
class TestWorkContent:
    @patch("apps.common.services.revalidation.requests.post")
    def test_works_crud_and_reorder(self, mock_revalidate_post, client, auth_headers, internal_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Unauthorized request without session token returns 401
        res = client.get("/api/admin/works", **internal_headers)
        assert res.status_code == 401

        # 2. Create work item
        res = client.post(
            "/api/admin/works",
            data={
                "title": "自然款半永久霧眉",
                "category": "眉部設計",
                "images": [
                    {"image_id": "demo-hero-banner-1", "image_alt": "霧眉成果照"},
                    {"image_id": "demo-hero-banner-2", "image_alt": "角度展示"},
                ],
                "sort_order": 1,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        work_1_id = res.json()["id"]
        assert res.json()["title"] == "自然款半永久霧眉"
        assert res.json()["category"] == "眉部設計"
        assert len(res.json()["images"]) == 2

        # 3. Create second work item
        res = client.post(
            "/api/admin/works",
            data={
                "title": "清新日式美睫設計",
                "category": "眼部設計",
                "images": [
                    {"image_id": "demo-hero-banner-1", "image_alt": "美睫封面"},
                ],
                "sort_order": 2,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        work_2_id = res.json()["id"]

        # 4. Partial update (toggle active, change category)
        res = client.patch(
            f"/api/admin/works/{work_2_id}",
            data={"is_active": False, "category": "眼部設計"},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        assert res.json()["is_active"] is False

        # 5. Public works API only returns active works
        res = client.get("/api/public/works", **internal_headers)
        assert res.status_code == 200
        public_items = res.json()
        assert len(public_items) == 1
        assert public_items[0]["id"] == work_1_id
        assert public_items[0]["title"] == "自然款半永久霧眉"
        assert public_items[0]["category"] == "眉部設計"

        # 6. Reorder works
        res = client.post(
            "/api/admin/works/reorder",
            data={"ids": [work_2_id, work_1_id]},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        ordered = res.json()
        assert ordered[0]["id"] == work_2_id
        assert ordered[1]["id"] == work_1_id

        # 7. Delete work item
        res = client.delete(
            f"/api/admin/works/{work_1_id}",
            **auth_headers,
        )
        assert res.status_code == 204
        assert WorkItem.objects.filter(id=work_1_id).count() == 0
