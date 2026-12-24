from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from apps.common.services.cloudflare import verify_cloudflare_image
from .models import BannerSlide, HeroSettings

MAX_ACTIVE_SLIDES = 6


class HeroSettingsSerializer(serializers.ModelSerializer):
    """
    Serializer for homepage hero copy (brand name & subtitle).
    """

    brand_name = serializers.CharField(
        max_length=200,
        help_text="品牌名稱（首頁主視覺大標題，支援換行）",
    )
    subtitle = serializers.CharField(
        max_length=500,
        allow_blank=True,
        default="",
        help_text="附言或品牌核心理念",
    )

    class Meta:
        model = HeroSettings
        fields = ["brand_name", "subtitle", "updated_at"]
        read_only_fields = ["updated_at"]


class AdminBannerSlideSerializer(serializers.ModelSerializer):
    """
    Serializer for Admin BannerSlide CRUD.
    """

    title = serializers.CharField(
        max_length=30, min_length=1, help_text="輪播大標題（1–30字）"
    )
    caption = serializers.CharField(
        allow_blank=True, default="", help_text="超連結或副標說明（選填）"
    )
    image_id = serializers.CharField(max_length=128, help_text="Cloudflare 媒體 ID")
    image_alt = serializers.CharField(
        max_length=100, allow_blank=True, default="", help_text="圖片替代文字（選填）"
    )
    sort_order = serializers.IntegerField(
        default=0, help_text="排序次序（數字愈小愈前）"
    )
    is_active = serializers.BooleanField(default=False, help_text="是否在前台首頁顯示")

    class Meta:
        model = BannerSlide
        fields = [
            "id",
            "title",
            "caption",
            "image_id",
            "image_alt",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_image_id(self, value):
        # Verify with Cloudflare that image actually exists and is not draft
        verify_cloudflare_image(value)
        return value

    def validate(self, attrs):
        is_active = attrs.get(
            "is_active", self.instance.is_active if self.instance else False
        )

        # 1. Check max active limit (max 6 active slides)
        if is_active:
            active_qs = BannerSlide.objects.filter(is_active=True)
            if self.instance:
                active_qs = active_qs.exclude(pk=self.instance.pk)
            if active_qs.count() >= MAX_ACTIVE_SLIDES:
                raise ValidationError(
                    {
                        "is_active": [
                            f"啟用中的輪播圖上限為 {MAX_ACTIVE_SLIDES} 張，請先停用其他圖片再啟用"
                        ]
                    }
                )

        # 2. Check last active slide rule (cannot deactivate the last active slide)
        if self.instance and self.instance.is_active and not is_active:
            active_count = BannerSlide.objects.filter(is_active=True).count()
            if active_count <= 1:
                exc = ValidationError(
                    {"is_active": ["至少需保留一張啟用中的輪播圖，無法停用最後一張"]},
                    code="last_active_slide",
                )
                exc.error_code = "last_active_slide"
                raise exc

        return attrs


class ReorderBannerSlidesSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="按期望順序排列之輪播圖 UUID 清單",
    )


class ImageUploadUrlRequestSerializer(serializers.Serializer):
    media_type = serializers.ChoiceField(
        choices=["image", "video"],
        default="image",
        required=False,
        help_text="上傳檔案類型（image 或 video，預設 image）",
    )


class ImageUploadUrlResponseSerializer(serializers.Serializer):
    upload_url = serializers.CharField(
        help_text="Cloudflare Direct Creator Upload 一次性上傳 URL"
    )
    image_id = serializers.CharField(
        help_text="預先產生的 Cloudflare 媒體 ID（圖片為 img_ 開頭，影片為 vid_ 開頭）"
    )
