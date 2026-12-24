import uuid
from django.db import models


class AboutItemType(models.TextChoices):
    TEXT = "text", "文字"
    IMAGE = "image", "圖片"


class AboutItem(models.Model):
    """
    關於我們內容項目（文字或圖片）。
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100, blank=True, default="", verbose_name="標題")
    description = models.TextField(blank=True, default="", verbose_name="詳細說明內文")
    type = models.CharField(
        max_length=10,
        choices=AboutItemType.choices,
        default=AboutItemType.TEXT,
        verbose_name="項目類型",
    )
    image_id = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="Cloudflare Image ID",
    )
    image_alt = models.CharField(
        max_length=100,
        blank=True,
        default="",
        verbose_name="圖片無障礙說明",
    )
    sort_order = models.PositiveIntegerField(default=0, db_index=True, verbose_name="排序順序")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="是否啟用顯示")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "about_items"
        ordering = ["sort_order", "created_at"]
        verbose_name = "關於我們項目"
        verbose_name_plural = "關於我們項目列表"

    def __str__(self):
        return f"[{self.get_type_display()}] {self.title} (active={self.is_active}, order={self.sort_order})"


class ServiceCategory(models.TextChoices):
    POWDER_BROWS = "powder-brows", "霧眉"
    HAIRLINE = "hairline", "髮際線"


class ServiceItem(models.Model):
    """
    服務介紹項目（包含名稱、說明、價格、多張圖片、排序與上下架狀態）。
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, verbose_name="服務名稱")
    category = models.CharField(
        max_length=50,
        choices=ServiceCategory.choices,
        default=ServiceCategory.POWDER_BROWS,
        verbose_name="服務分類",
    )
    description = models.TextField(blank=True, default="", verbose_name="服務詳細說明")
    price = models.CharField(max_length=50, blank=True, default="", verbose_name="服務價格")
    images = models.JSONField(default=list, blank=True, verbose_name="服務圖片列表")
    sort_order = models.PositiveIntegerField(default=0, db_index=True, verbose_name="排序順序")
    url = models.CharField(max_length=500, blank=True, default="", verbose_name="相關網址")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="是否上架")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "service_items"
        ordering = ["sort_order", "created_at"]
        verbose_name = "服務介紹項目"
        verbose_name_plural = "服務介紹項目列表"

    def __str__(self):
        return f"{self.name} (price={self.price}, active={self.is_active}, order={self.sort_order})"


class WorkCategory(models.TextChoices):
    EYEBROW = "眉部設計", "眉部設計"
    EYE = "眼部設計", "眼部設計"
    LIP = "唇部設計", "唇部設計"


class WorkItem(models.Model):
    """
    作品集項目（包含標題、分類、多張圖片、排序與上下架狀態）。
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100, verbose_name="作品標題")
    category = models.CharField(
        max_length=50,
        choices=WorkCategory.choices,
        default=WorkCategory.EYEBROW,
        verbose_name="作品分類",
    )
    images = models.JSONField(default=list, blank=True, verbose_name="作品圖片列表")
    sort_order = models.PositiveIntegerField(default=0, db_index=True, verbose_name="排序順序")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="是否上架")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "work_items"
        ordering = ["sort_order", "created_at"]
        verbose_name = "作品集項目"
        verbose_name_plural = "作品集項目列表"

    def __str__(self):
        return f"[{self.category}] {self.title} (active={self.is_active}, order={self.sort_order})"


class ReviewItem(models.Model):
    """
    評價截圖或成果照片項目（純圖片展示、無障礙說明、排序與上下架狀態）。
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100, blank=True, default="", verbose_name="評價備註或標題")
    image_id = models.CharField(max_length=128, verbose_name="Cloudflare Image ID")
    image_alt = models.CharField(max_length=100, blank=True, default="", verbose_name="圖片無障礙說明 (alt)")
    sort_order = models.PositiveIntegerField(default=0, db_index=True, verbose_name="排序順序")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="是否上架")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "review_items"
        ordering = ["sort_order", "created_at"]
        verbose_name = "評價項目"
        verbose_name_plural = "評價項目列表"

    def __str__(self):
        label = self.title or self.image_alt or self.image_id
        return f"[評價] {label} (active={self.is_active}, order={self.sort_order})"


class FaqItem(models.Model):
    """
    常見問題項目（問題題目、詳細回答、排序次序、上下架狀態）。
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.CharField(max_length=200, verbose_name="常見問題題目")
    answer = models.TextField(verbose_name="問題詳細解答")
    sort_order = models.PositiveIntegerField(default=0, db_index=True, verbose_name="排序順序")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="是否上架")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "faq_items"
        ordering = ["sort_order", "created_at"]
        verbose_name = "常見問題項目"
        verbose_name_plural = "常見問題項目列表"

    def __str__(self):
        return f"[FAQ] {self.question} (active={self.is_active}, order={self.sort_order})"

