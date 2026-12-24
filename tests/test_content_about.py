import pytest
from unittest.mock import patch
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from apps.authentication.models import AdminSession
from apps.content.models import AboutItem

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
class TestAboutContent:
    @patch("apps.common.services.revalidation.requests.post")
    def test_about_items_crud_and_reorder(self, mock_revalidate_post, client, auth_headers, internal_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Create text item
        res = client.post(
            "/api/admin/about",
            data={
                "title": "先對話，再設計",
                "description": "每一次服務都從諮詢開始。",
                "type": "text",
                "sort_order": 1,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        text_item_id = res.json()["id"]

        # 2. Create image item
        res = client.post(
            "/api/admin/about",
            data={
                "title": "工作室照片",
                "description": "簡約舒適的空間。",
                "type": "image",
                "image_id": "demo-hero-banner-1",
                "image_alt": "環境照",
                "sort_order": 2,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        img_item_id = res.json()["id"]

        # 3. Validation error: image type without image_id
        res = client.post(
            "/api/admin/about",
            data={
                "title": "缺圖的項目",
                "type": "image",
                "image_id": "",
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 400

        # 4. Partial update (Patch)
        res = client.patch(
            f"/api/admin/about/{text_item_id}",
            data={"title": "先對話，再設計（更新）"},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        assert res.json()["title"] == "先對話，再設計（更新）"

        # 5. Reorder
        res = client.post(
            "/api/admin/about/reorder",
            data={"ids": [img_item_id, text_item_id]},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        ordered_ids = [item["id"] for item in res.json()]
        assert ordered_ids == [img_item_id, text_item_id]

        # 6. Public API check
        pub_res = client.get("/api/public/about", **internal_headers)
        assert pub_res.status_code == 200
        pub_data = pub_res.json()
        assert len(pub_data) >= 2
        assert pub_data[0]["id"] == img_item_id

        # 7. Delete
        del_res = client.delete(f"/api/admin/about/{text_item_id}", **auth_headers)
        assert del_res.status_code == 204
