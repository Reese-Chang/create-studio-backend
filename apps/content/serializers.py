from rest_framework import serializers
from apps.common.services.cloudflare import verify_cloudflare_image
from .models import AboutItem, AboutItemType, ServiceItem, ServiceCategory, WorkItem, WorkCategory, ReviewItem, FaqItem


class AdminAboutItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Admin AboutItem CRUD.
    """
    title = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="項目標題（1–100字，文字類型必填）")
    description = serializers.CharField(allow_blank=True, default="", help_text="詳細說明內文")
    type = serializers.ChoiceField(
        choices=AboutItemType.choices,
        default=AboutItemType.TEXT,
        help_text="項目類型：text(文字) 或 image(圖片)",
    )
    image_id = serializers.CharField(
        max_length=128,
        allow_blank=True,
        default="",
        help_text="Cloudflare Image ID（當 type 為 image 時必填）",
    )
    image_alt = serializers.CharField(
        max_length=100,
        allow_blank=True,
        default="",
        help_text="圖片替代文字（無障礙說明）",
    )
    sort_order = serializers.IntegerField(default=0, help_text="排序次序（數字愈小愈前）")
    is_active = serializers.BooleanField(default=True, help_text="是否在前台顯示")

    class Meta:
        model = AboutItem
        fields = [
            "id",
            "title",
            "description",
            "type",
            "image_id",
            "image_alt",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        item_type = attrs.get("type", self.instance.type if self.instance else AboutItemType.TEXT)
        title = attrs.get("title", self.instance.title if self.instance else "")
        if title:
            title = title.strip()

        if item_type == AboutItemType.TEXT and not title:
            raise serializers.ValidationError({"title": ["當類型為文字時，標題為必填"]})

        image_id = attrs.get("image_id", self.instance.image_id if self.instance else "")
        if image_id:
            image_id = image_id.strip()

        if item_type == AboutItemType.IMAGE and not image_id:
            raise serializers.ValidationError({"image_id": ["當類型為圖片時，必須提供圖片（image_id）"]})

        if image_id and not (
            image_id.startswith("http://")
            or image_id.startswith("https://")
            or image_id.startswith("/")
            or image_id.startswith("demo-")
        ):
            verify_cloudflare_image(image_id)

        return attrs


class ReorderAboutItemsSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="按期望順序排列之關於我們項目 UUID 清單",
    )


class PublicAboutItemSerializer(serializers.Serializer):
    id = serializers.UUIDField(help_text="項目 UUID")
    title = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="項目標題")
    description = serializers.CharField(allow_blank=True, default="", help_text="詳細說明內文")
    type = serializers.ChoiceField(choices=AboutItemType.choices, help_text="項目類型：text 或 image")
    image_id = serializers.CharField(allow_blank=True, default="", help_text="Cloudflare Image ID")
    image_alt = serializers.CharField(allow_blank=True, default="", help_text="圖片無障礙說明")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序")


class ServiceImageItemSerializer(serializers.Serializer):
    image_id = serializers.CharField(max_length=128, help_text="Cloudflare Image ID")
    image_alt = serializers.CharField(max_length=100, allow_blank=True, default="", required=False, help_text="圖片說明")
    title = serializers.CharField(max_length=100, allow_blank=True, default="", required=False, help_text="圖片標題")
    description = serializers.CharField(allow_blank=True, default="", required=False, help_text="圖片描述")


class AdminServiceItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Admin ServiceItem CRUD.
    """
    name = serializers.CharField(max_length=100, help_text="服務名稱（必填）")
    category = serializers.ChoiceField(
        choices=ServiceCategory.choices,
        default=ServiceCategory.POWDER_BROWS,
        help_text="服務分類（霧眉、髮際線）",
    )
    description = serializers.CharField(allow_blank=True, default="", help_text="服務詳細說明")
    price = serializers.CharField(max_length=50, allow_blank=True, default="", help_text="服務價格，如 5,000")
    url = serializers.CharField(max_length=500, allow_blank=True, default="", required=False, help_text="服務相關網址/預約連結")
    images = ServiceImageItemSerializer(many=True, required=False, default=list, help_text="圖片陣列")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序（數字愈小愈前）")
    is_active = serializers.BooleanField(default=True, help_text="是否上架")

    class Meta:
        model = ServiceItem
        fields = [
            "id",
            "name",
            "category",
            "description",
            "price",
            "url",
            "images",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value):
        name = value.strip()
        if not name:
            raise serializers.ValidationError("服務名稱不可為空")
        return name

    def validate_images(self, value):
        for img in value:
            image_id = img.get("image_id", "").strip()
            if not image_id:
                raise serializers.ValidationError("圖片項目中的 image_id 不可為空")
            if not (
                image_id.startswith("http://")
                or image_id.startswith("https://")
                or image_id.startswith("/")
                or image_id.startswith("demo-")
            ):
                verify_cloudflare_image(image_id)
        return value


class ReorderServiceItemsSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="按期望順序排列之服務介紹項目 UUID 清單",
    )


class PublicServiceItemSerializer(serializers.Serializer):
    id = serializers.UUIDField(help_text="服務項目 UUID")
    name = serializers.CharField(max_length=100, help_text="服務名稱")
    category = serializers.ChoiceField(
        choices=ServiceCategory.choices,
        help_text="服務分類代碼：powder-brows（霧眉）或 hairline（髮際線）",
    )
    description = serializers.CharField(allow_blank=True, default="", help_text="服務詳細說明")
    price = serializers.CharField(max_length=50, allow_blank=True, default="", help_text="服務價格")
    url = serializers.CharField(max_length=500, allow_blank=True, default="", required=False, help_text="服務相關網址/預約連結")
    images = ServiceImageItemSerializer(many=True, help_text="圖片陣列")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序")


class WorkImageItemSerializer(serializers.Serializer):
    image_id = serializers.CharField(max_length=128, help_text="Cloudflare Image ID")
    image_alt = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="圖片說明")


class AdminWorkItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Admin WorkItem CRUD.
    """
    title = serializers.CharField(max_length=100, help_text="作品標題（必填）")
    category = serializers.ChoiceField(
        choices=WorkCategory.choices,
        default=WorkCategory.EYEBROW,
        help_text="作品分類（眉部設計、眼部設計、唇部設計）",
    )
    images = WorkImageItemSerializer(many=True, required=False, default=list, help_text="圖片陣列")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序（數字愈小愈前）")
    is_active = serializers.BooleanField(default=True, help_text="是否上架")

    class Meta:
        model = WorkItem
        fields = [
            "id",
            "title",
            "category",
            "images",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_title(self, value):
        title = value.strip()
        if not title:
            raise serializers.ValidationError("作品標題不可為空")
        return title

    def validate_images(self, value):
        for img in value:
            image_id = img.get("image_id", "").strip()
            if not image_id:
                raise serializers.ValidationError("圖片項目中的 image_id 不可為空")
            if not (
                image_id.startswith("http://")
                or image_id.startswith("https://")
                or image_id.startswith("/")
                or image_id.startswith("demo-")
            ):
                verify_cloudflare_image(image_id)
        return value


class ReorderWorkItemsSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="按期望順序排列之作品集項目 UUID 清單",
    )


class PublicWorkItemSerializer(serializers.Serializer):
    id = serializers.UUIDField(help_text="作品項目 UUID")
    title = serializers.CharField(max_length=100, help_text="作品標題")
    category = serializers.CharField(max_length=50, help_text="作品分類")
    images = WorkImageItemSerializer(many=True, help_text="圖片陣列")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序")


class AdminReviewItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Admin ReviewItem CRUD.
    """
    title = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="評價備註或標題（選填）")
    image_id = serializers.CharField(max_length=128, help_text="Cloudflare Image ID（必填）")
    image_alt = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="圖片無障礙說明 (alt)")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序（數字愈小愈前）")
    is_active = serializers.BooleanField(default=True, help_text="是否上架")

    class Meta:
        model = ReviewItem
        fields = [
            "id",
            "title",
            "image_id",
            "image_alt",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_image_id(self, value):
        image_id = value.strip()
        if not image_id:
            raise serializers.ValidationError("image_id 不可為空")
        if not (
            image_id.startswith("http://")
            or image_id.startswith("https://")
            or image_id.startswith("/")
            or image_id.startswith("demo-")
        ):
            verify_cloudflare_image(image_id)
        return image_id


class ReorderReviewItemsSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="按期望順序排列之評價項目 UUID 清單",
    )


class PublicReviewItemSerializer(serializers.Serializer):
    id = serializers.UUIDField(help_text="評價項目 UUID")
    title = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="評價備註或標題")
    image_id = serializers.CharField(max_length=128, help_text="Cloudflare Image ID")
    image_alt = serializers.CharField(max_length=100, allow_blank=True, default="", help_text="圖片無障礙說明")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序")


class AdminFaqItemSerializer(serializers.ModelSerializer):
    """
    Serializer for Admin FaqItem CRUD.
    """
    question = serializers.CharField(max_length=200, help_text="常見問題題目（必填）")
    answer = serializers.CharField(help_text="問題詳細解答（必填）")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序（數字愈小愈前）")
    is_active = serializers.BooleanField(default=True, help_text="是否上架")

    class Meta:
        model = FaqItem
        fields = [
            "id",
            "question",
            "answer",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_question(self, value):
        q = value.strip()
        if not q:
            raise serializers.ValidationError("問題題目不可為空")
        return q

    def validate_answer(self, value):
        a = value.strip()
        if not a:
            raise serializers.ValidationError("問題回答不可為空")
        return a


class ReorderFaqItemsSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        help_text="按期望順序排列之常見問題項目 UUID 清單",
    )


class PublicFaqItemSerializer(serializers.Serializer):
    id = serializers.UUIDField(help_text="常見問題項目 UUID")
    question = serializers.CharField(max_length=200, help_text="常見問題題目")
    answer = serializers.CharField(help_text="問題詳細解答")
    sort_order = serializers.IntegerField(default=0, help_text="排序次序")

