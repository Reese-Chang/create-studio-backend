import pytest
from unittest.mock import patch
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from apps.authentication.models import AdminSession
from apps.content.models import FaqItem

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
class TestFaqContent:
    @patch("apps.common.services.revalidation.requests.post")
    def test_faq_crud_and_reorder(self, mock_revalidate_post, client, auth_headers, internal_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Unauthorized request without session token returns 401
        res = client.get("/api/admin/faq", **internal_headers)
        assert res.status_code == 401

        # 2. Create faq item
        res = client.post(
            "/api/admin/faq",
            data={
                "question": "如何預約服務？",
                "answer": "歡迎透過 LINE 與我們聯繫，告訴我們想了解的服務與方便的時段。",
                "sort_order": 1,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        faq_1_id = res.json()["id"]
        assert res.json()["question"] == "如何預約服務？"

        # 3. Create second faq item
        res = client.post(
            "/api/admin/faq",
            data={
                "question": "可以先諮詢嗎？",
                "answer": "可以，歡迎先和我們聊聊你的想法與喜歡的風格。",
                "sort_order": 2,
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 201
        faq_2_id = res.json()["id"]

        # 4. Partial update (toggle active, change answer)
        res = client.patch(
            f"/api/admin/faq/{faq_2_id}",
            data={"is_active": False, "answer": "更新後解答"},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        assert res.json()["is_active"] is False
        assert res.json()["answer"] == "更新後解答"

        # 5. Public faq API only returns active faqs
        res = client.get("/api/public/faq", **internal_headers)
        assert res.status_code == 200
        public_items = res.json()
        assert len(public_items) == 1
        assert public_items[0]["id"] == faq_1_id
        assert public_items[0]["question"] == "如何預約服務？"

        # 6. Reorder faqs
        res = client.post(
            "/api/admin/faq/reorder",
            data={"ids": [faq_2_id, faq_1_id]},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200
        ordered = res.json()
        assert ordered[0]["id"] == faq_2_id
        assert ordered[1]["id"] == faq_1_id

        # 7. Delete faq item
        res = client.delete(
            f"/api/admin/faq/{faq_1_id}",
            **auth_headers,
        )
        assert res.status_code == 204
        assert FaqItem.objects.filter(id=faq_1_id).count() == 0
