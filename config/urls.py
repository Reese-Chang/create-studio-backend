from django.urls import path
from rest_framework.routers import SimpleRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from apps.common.views import health_check, PublicBannerSlideListView, PublicHeroSettingsView
from apps.authentication.views import LoginView, LogoutView, MeView
from apps.banner_slides.views import (
    AdminBannerSlideViewSet,
    ImageUploadUrlView,
    AdminHeroSettingsView,
)
from apps.content.views import (
    AdminAboutViewSet,
    PublicAboutListView,
    AdminServiceViewSet,
    PublicServiceListView,
    AdminWorkViewSet,
    PublicWorkListView,
    AdminReviewViewSet,
    PublicReviewListView,
    AdminFaqViewSet,
    PublicFaqListView,
)

router = SimpleRouter(trailing_slash=False)
router.register(r"api/admin/banner-slides", AdminBannerSlideViewSet, basename="admin_banner_slides")
router.register(r"api/admin/about", AdminAboutViewSet, basename="admin_about")
router.register(r"api/admin/services", AdminServiceViewSet, basename="admin_services")
router.register(r"api/admin/works", AdminWorkViewSet, basename="admin_works")
router.register(r"api/admin/reviews", AdminReviewViewSet, basename="admin_reviews")
router.register(r"api/admin/faq", AdminFaqViewSet, basename="admin_faq")

# NOTE: Task 8 explicitly specifies NOT mounting django.contrib.admin to prevent confusion and reduce attack surface.
urlpatterns = [
    # Health check
    path("health/", health_check, name="health_check"),

    # OpenAPI Schema (Task 6)
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("schema/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),

    # Public Content APIs
    path("api/public/banner-slides", PublicBannerSlideListView.as_view(), name="public_banner_slides"),
    path("api/public/hero-settings", PublicHeroSettingsView.as_view(), name="public_hero_settings"),
    path("api/public/about", PublicAboutListView.as_view(), name="public_about"),
    path("api/public/services", PublicServiceListView.as_view(), name="public_services"),
    path("api/public/works", PublicWorkListView.as_view(), name="public_works"),
    path("api/public/reviews", PublicReviewListView.as_view(), name="public_reviews"),
    path("api/public/faq", PublicFaqListView.as_view(), name="public_faq"),

    # Admin Authentication APIs (Phase 2)
    path("api/admin/auth/login", LoginView.as_view(), name="admin_auth_login"),
    path("api/admin/auth/logout", LogoutView.as_view(), name="admin_auth_logout"),
    path("api/admin/auth/me", MeView.as_view(), name="admin_auth_me"),

    # Admin Hero Settings
    path("api/admin/hero-settings", AdminHeroSettingsView.as_view(), name="admin_hero_settings"),

    # Admin Images (Phase 3)
    path("api/admin/images/upload-url", ImageUploadUrlView.as_view(), name="admin_images_upload_url"),
] + router.urls
