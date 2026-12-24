from rest_framework import serializers


class ErrorResponseSerializer(serializers.Serializer):
    error_code = serializers.CharField(help_text="Machine-readable error enum code")
    message = serializers.CharField(help_text="Human-readable error message in Traditional Chinese")
    fields = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()),
        required=False,
        default=dict,
        help_text="Field-level validation error messages",
    )


class PublicBannerSlideSerializer(serializers.Serializer):
    id = serializers.UUIDField(help_text="Banner slide UUID")
    title = serializers.CharField(max_length=30, help_text="Slide main title")
    caption = serializers.CharField(max_length=60, allow_blank=True, default="", help_text="Slide subtitle / caption")
    image_id = serializers.CharField(help_text="Cloudflare image ID")
    image_alt = serializers.CharField(max_length=100, help_text="Image accessible alt text")
    sort_order = serializers.IntegerField(default=0, help_text="Sort order index")
