import pytest
from unittest.mock import patch
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from apps.authentication.models import AdminSession
from apps.content.models import ReviewItem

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
class TestReviewContent:
    @patch("apps.common.services.revalidation.requests.post")
    def test_reviews_crud_and_reorder(self, mock_revalidate_post, client, auth_headers, internal_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Unauthorized request without session token returns 401
        res = client.get("/api/admin/reviews", **internal_headers)
        assert res.status_code == 401

        # 2. Create review item
        res = client.post(
            "/api/admin/reviews",
            data={
                "title": "霧眉自然好看好評對話",
                "image_id": "demo-hero-banner-1",
                "image_alt": "顧客 LINE 好評截圖",
                "sort_order": 1,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        review_1_id = res.json()["id"]
        assert res.json()["title"] == "霧眉自然好看好評對話"
        assert res.json()["image_id"] == "demo-hero-banner-1"

        # 3. Create second review item
        res = client.post(
            "/api/admin/reviews",
            data={
                "title": "日式美睫成果照回饋",
                "image_id": "demo-hero-banner-2",
                "image_alt": "顧客日式美睫自拍照",
                "sort_order": 2,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        review_2_id = res.json()["id"]

        # 4. Partial update (toggle active, update title)
        res = client.patch(
            f"/api/admin/reviews/{review_2_id}",
            data={"is_active": False, "title": "更新備註"},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        assert res.json()["is_active"] is False
        assert res.json()["title"] == "更新備註"

        # 5. Public reviews API only returns active reviews
        res = client.get("/api/public/reviews", **internal_headers)
        assert res.status_code == 200
        public_items = res.json()
        assert len(public_items) == 1
        assert public_items[0]["id"] == review_1_id
        assert public_items[0]["image_id"] == "demo-hero-banner-1"

        # 6. Reorder reviews
        res = client.post(
            "/api/admin/reviews/reorder",
            data={"ids": [review_2_id, review_1_id]},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        ordered = res.json()
        assert ordered[0]["id"] == review_2_id
        assert ordered[1]["id"] == review_1_id

        # 7. Delete review item
        res = client.delete(
            f"/api/admin/reviews/{review_1_id}",
            **auth_headers,
        )
        assert res.status_code == 204
        assert ReviewItem.objects.filter(id=review_1_id).count() == 0
