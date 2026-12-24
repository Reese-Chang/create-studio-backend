import pytest
from unittest.mock import patch
from django.test import Client
from django.conf import settings
from django.contrib.auth import get_user_model
from apps.authentication.models import AdminSession
from apps.banner_slides.models import BannerSlide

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
class TestPhase3ContentAndMedia:
    def test_cloudflare_upload_url_endpoint(self, client, auth_headers):
        response = client.post("/api/admin/images/upload-url", **auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "upload_url" in data
        assert "image_id" in data
        assert (
            "mock-upload" in data["upload_url"]
            or "upload.imagedelivery.net" in data["upload_url"]
            or "r2.cloudflarestorage.com" in data["upload_url"]
        )

    @patch("apps.common.services.revalidation.requests.post")
    def test_banner_slides_crud(self, mock_revalidate_post, client, auth_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Create slide
        create_payload = {
            "title": "春季自然美睫",
            "caption": "給您最自然的輕盈眼神",
            "image_id": "cf-sample-img-1",
            "image_alt": "春季美睫示範特寫照",
            "is_active": False,
        }
        res_create = client.post(
            "/api/admin/banner-slides",
            data=create_payload,
            content_type="application/json",
            **auth_headers,
        )
        assert res_create.status_code == 201
        created_data = res_create.json()
        slide_id = created_data["id"]
        assert created_data["title"] == "春季自然美睫"
        assert created_data["is_active"] is False

        # 2. List slides
        res_list = client.get("/api/admin/banner-slides", **auth_headers)
        assert res_list.status_code == 200
        slides = res_list.json()
        assert len(slides) == 1
        assert slides[0]["id"] == slide_id

        # 3. Retrieve single slide
        res_get = client.get(f"/api/admin/banner-slides/{slide_id}", **auth_headers)
        assert res_get.status_code == 200
        assert res_get.json()["id"] == slide_id

        # 4. Patch slide
        res_patch = client.patch(
            f"/api/admin/banner-slides/{slide_id}",
            data={"title": "春季柔霧眉", "is_active": True},
            content_type="application/json",
            **auth_headers,
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["title"] == "春季柔霧眉"
        assert res_patch.json()["is_active"] is True

        # Verify revalidation was called with tag
        assert mock_revalidate_post.called

        # 5. Delete slide (can delete if there's no active constraint violation or by adding another)
        # Create a second active slide first so deleting this one won't violate "last active slide" rule
        client.post(
            "/api/admin/banner-slides",
            data={
                "title": "第二張輪播",
                "image_id": "cf-sample-img-2",
                "image_alt": "第二張輪播圖",
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        res_del = client.delete(f"/api/admin/banner-slides/{slide_id}", **auth_headers)
        assert res_del.status_code == 204

    def test_max_active_slides_limit_is_6(self, client, auth_headers):
        # Create 6 active slides
        for i in range(6):
            BannerSlide.objects.create(
                title=f"輪播 {i+1}",
                image_id=f"cf-img-{i+1}",
                image_alt=f"Alt {i+1}",
                is_active=True,
                sort_order=i,
            )

        # Attempt to create or activate a 7th slide
        res = client.post(
            "/api/admin/banner-slides",
            data={
                "title": "第 7 張輪播",
                "image_id": "cf-img-7",
                "image_alt": "Alt 7",
                "is_active": True,
            },
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 400
        data = res.json()
        assert "上限為 6 張" in str(data["fields"])

    def test_cannot_deactivate_last_active_slide(self, client, auth_headers):
        slide = BannerSlide.objects.create(
            title="唯一啟用中的輪播",
            image_id="cf-img-only",
            image_alt="唯一輪播",
            is_active=True,
        )

        res = client.patch(
            f"/api/admin/banner-slides/{slide.id}",
            data={"is_active": False},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 400
        data = res.json()
        assert data["error_code"] == "last_active_slide"
        assert "至少需保留一張啟用中的輪播圖" in str(data["fields"])

    def test_cannot_delete_last_active_slide(self, client, auth_headers):
        slide = BannerSlide.objects.create(
            title="唯一啟用中的輪播",
            image_id="cf-img-only",
            image_alt="唯一輪播",
            is_active=True,
        )

        res = client.delete(f"/api/admin/banner-slides/{slide.id}", **auth_headers)
        assert res.status_code == 400
        data = res.json()
        assert data["error_code"] == "last_active_slide"
        assert "無法刪除最後一張" in data["message"]

    def test_reorder_slides(self, client, auth_headers):
        s1 = BannerSlide.objects.create(title="S1", image_id="img1", image_alt="a1", sort_order=0)
        s2 = BannerSlide.objects.create(title="S2", image_id="img2", image_alt="a2", sort_order=1)
        s3 = BannerSlide.objects.create(title="S3", image_id="img3", image_alt="a3", sort_order=2)

        # Request new order: s3, s1, s2
        res = client.post(
            "/api/admin/banner-slides/reorder",
            data={"ids": [str(s3.id), str(s1.id), str(s2.id)]},
            content_type="application/json",
            **auth_headers,
        )
        assert res.status_code == 200

        # Reload from DB
        s3.refresh_from_db()
        s1.refresh_from_db()
        s2.refresh_from_db()
        assert s3.sort_order == 0
        assert s1.sort_order == 1
        assert s2.sort_order == 2

    def test_public_banner_slides_endpoint(self, client, internal_headers):
        # 1 active slide, 1 inactive slide
        BannerSlide.objects.create(
            title="前台啟用輪播",
            caption="前台看得到",
            image_id="cf-active-1",
            image_alt="前台圖片描述",
            is_active=True,
            sort_order=0,
        )
        BannerSlide.objects.create(
            title="後台停用輪播",
            caption="前台看不到",
            image_id="cf-inactive-1",
            image_alt="停用圖片描述",
            is_active=False,
            sort_order=1,
        )

        res = client.get("/api/public/banner-slides", **internal_headers)
        assert res.status_code == 200
        slides = res.json()
        assert len(slides) == 1
        assert slides[0]["title"] == "前台啟用輪播"
        assert "created_at" not in slides[0]
        assert "updated_at" not in slides[0]

    @patch("apps.common.services.revalidation.requests.post")
    def test_hero_settings_admin_and_public(self, mock_revalidate_post, client, auth_headers, internal_headers):
        mock_revalidate_post.return_value.status_code = 200

        # 1. Get default settings
        res = client.get("/api/admin/hero-settings", **auth_headers)
        assert res.status_code == 200
        data = res.json()
        assert "brand_name" in data
        assert "subtitle" in data

        # 2. Update settings via PATCH
        patch_payload = {
            "brand_name": "創造美學\nCreate Studio Testing",
            "subtitle": "全新測試附言內容",
        }
        patch_res = client.patch(
            "/api/admin/hero-settings",
            data=patch_payload,
            content_type="application/json",
            **auth_headers,
        )
        assert patch_res.status_code == 200
        updated = patch_res.json()
        assert updated["brand_name"] == patch_payload["brand_name"]
        assert updated["subtitle"] == patch_payload["subtitle"]
        mock_revalidate_post.assert_called()

        # 3. Public endpoint fetches the updated settings
        pub_res = client.get("/api/public/hero-settings", **internal_headers)
        assert pub_res.status_code == 200
        pub_data = pub_res.json()
        assert pub_data["brand_name"] == patch_payload["brand_name"]
        assert pub_data["subtitle"] == patch_payload["subtitle"]

