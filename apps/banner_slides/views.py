import logging
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from drf_spectacular.utils import extend_schema
from apps.common.serializers import ErrorResponseSerializer
from apps.common.services.revalidation import send_revalidation_request
from apps.common.services.cloudflare import generate_direct_upload_url
from .models import BannerSlide, HeroSettings
from .serializers import (
    AdminBannerSlideSerializer,
    ReorderBannerSlidesSerializer,
    ImageUploadUrlRequestSerializer,
    ImageUploadUrlResponseSerializer,
    HeroSettingsSerializer,
)

logger = logging.getLogger(__name__)


class AdminBannerSlideViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Admin Banner Slides (/api/admin/banner-slides).
    """
    queryset = BannerSlide.objects.all().order_by("sort_order", "created_at")
    serializer_class = AdminBannerSlideSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["banner-slides"]))
        logger.info("Admin created banner slide: %s (id: %s)", instance.title, instance.id)

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["banner-slides"]))
        logger.info("Admin updated banner slide: %s (id: %s)", instance.title, instance.id)

    def perform_destroy(self, instance):
        if instance.is_active:
            active_count = BannerSlide.objects.filter(is_active=True).count()
            if active_count <= 1:
                exc = ValidationError(
                    {"detail": "至少需保留一張啟用中的輪播圖，無法刪除最後一張"}
                )
                exc.error_code = "last_active_slide"
                raise exc

        slide_id = instance.id
        title = instance.title
        with transaction.atomic():
            instance.delete()
            transaction.on_commit(lambda: send_revalidation_request(["banner-slides"]))
        logger.info("Admin deleted banner slide: %s (id: %s)", title, slide_id)

    @extend_schema(
        summary="Reorder Banner Slides",
        request=ReorderBannerSlidesSerializer,
        responses={
            200: AdminBannerSlideSerializer(many=True),
            400: ErrorResponseSerializer,
        },
        tags=["Admin Banner Slides"],
    )
    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        serializer = ReorderBannerSlidesSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "排序資料格式有誤",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        slide_ids = serializer.validated_data["ids"]
        slides_dict = {slide.id: slide for slide in BannerSlide.objects.filter(id__in=slide_ids)}

        if len(slides_dict) != len(slide_ids):
            return Response(
                {
                    "error_code": "not_found",
                    "message": "部分輪播圖 ID 不存在，無法完成排序",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, slide_id in enumerate(slide_ids):
                slide = slides_dict[slide_id]
                slide.sort_order = index
                slide.save(update_fields=["sort_order"])

            transaction.on_commit(lambda: send_revalidation_request(["banner-slides"]))

        updated_slides = BannerSlide.objects.all().order_by("sort_order", "created_at")
        return Response(AdminBannerSlideSerializer(updated_slides, many=True).data, status=status.HTTP_200_OK)


class ImageUploadUrlView(APIView):
    """
    POST /api/admin/images/upload-url
    Generates a one-time Direct Creator Upload URL for Cloudflare R2 or Images.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get Cloudflare Direct Upload URL",
        request=ImageUploadUrlRequestSerializer,
        responses={
            200: ImageUploadUrlResponseSerializer,
            400: ErrorResponseSerializer,
            401: ErrorResponseSerializer,
            502: ErrorResponseSerializer,
        },
        tags=["Admin Images"],
    )
    def post(self, request):
        serializer = ImageUploadUrlRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        media_type = serializer.validated_data.get("media_type", "image")
        upload_data = generate_direct_upload_url(expiry_minutes=30, media_type=media_type)
        return Response(upload_data, status=status.HTTP_200_OK)


class AdminHeroSettingsView(APIView):
    """
    GET /api/admin/hero-settings
    PATCH /api/admin/hero-settings
    Get and update homepage hero copy (brand name & subtitle).
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get homepage hero copy settings",
        responses={
            200: HeroSettingsSerializer,
            401: ErrorResponseSerializer,
        },
        tags=["Admin Banner Slides"],
    )
    def get(self, request):
        settings = HeroSettings.load()
        serializer = HeroSettingsSerializer(settings)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Update homepage hero copy settings",
        request=HeroSettingsSerializer,
        responses={
            200: HeroSettingsSerializer,
            400: ErrorResponseSerializer,
            401: ErrorResponseSerializer,
        },
        tags=["Admin Banner Slides"],
    )
    def patch(self, request):
        settings = HeroSettings.load()
        serializer = HeroSettingsSerializer(settings, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["banner-slides", "hero-settings"]))
        logger.info("Admin updated hero copy settings")
        return Response(serializer.data, status=status.HTTP_200_OK)

