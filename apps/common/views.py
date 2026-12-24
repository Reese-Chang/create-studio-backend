from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_spectacular.utils import extend_schema
from .serializers import PublicBannerSlideSerializer, ErrorResponseSerializer


def health_check(request):
    """Simple health check endpoint bypassing /api/* internal token requirement."""
    return JsonResponse({"status": "ok"})


from apps.banner_slides.models import BannerSlide, HeroSettings
from apps.banner_slides.serializers import HeroSettingsSerializer


class PublicBannerSlideListView(APIView):
    """
    Public API for active banner slides.
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="List active banner slides for frontend site",
        responses={
            200: PublicBannerSlideSerializer(many=True),
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        slides = BannerSlide.objects.filter(is_active=True).order_by("sort_order", "created_at")
        serializer = PublicBannerSlideSerializer(slides, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class PublicHeroSettingsView(APIView):
    """
    Public API for homepage hero copy settings.
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="Get active homepage hero copy settings for frontend site",
        responses={
            200: HeroSettingsSerializer,
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        settings = HeroSettings.load()
        serializer = HeroSettingsSerializer(settings)
        return Response(serializer.data, status=status.HTTP_200_OK)

